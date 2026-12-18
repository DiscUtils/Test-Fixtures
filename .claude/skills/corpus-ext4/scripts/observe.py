#!/usr/bin/env python3
"""ext4 observe (corpus-build section 4, fixture.md section 7): observe a built fixture with the origin driver in the build VM and
the e2fsprogs tools on the host, on copies, and write its view, dump, tally, manifest and observation.

Usage (in WSL as root):
    python3 .claude/skills/corpus-ext4/scripts/observe.py <slug> [--packing catalog/ext4/packing.json] [--work /root/corpus-observe]
                                                          [--no-validate]

Reads <slug>-img0.vhdx from the image store (fixturelib.image_dir("ext4")) and images/ext4/<slug>.build.json (the cases its log
introduces, and the mount options of its first mount for the reader run), and the packing entry (variant values). The disk is
unpacked sparsely from its VHDX once (fixturelib.unpack_image, under --work: on XFS for a disk above 16 TiB) and every run works on
its own sparse copy of that raw disk; the store file is hashed before and after. The fixture's content seed is its slug.
A fixture that shares another fixture's image (its manifest, from new-fixture.py --shares, names the owner's file) reads that
image; the content seed is then the owner's slug, the owner's log gives the mount options, and proofs run only where the owner's did.
When images/ext4/<slug>.keys.json exists, every VM mount (view, reader run, the view after the checker) adds its keys right after
mounting (vmjob.py --keys, fsop.add_keys), and the manifest's view entry names the keys file (`keys`).
  view     copy a, in the build VM (vmjob.py view): mounted ro,noload by the pinned kernel; per entry lstat, statx, the inode
           ioctls (flags, generation, fsxattr), FIEMAP, xattrs, readlink, holes and content; for the volume statfs, the label and
           UUID ioctls, mountinfo and /sys/fs/ext4/<dev>/. These are the `reader` keys, the only keys of the view.
  dump     copy a, on the host: `dumpe2fs <img>` and `debugfs -f <cmds> <img>` with `stat <N>` and `ex <N>` of every object the
           view shows, raw, TZ=UTC: <slug>.dump.txt.
  tally    tools/corpus/common/tally.py on the image: the facts (tally_ext4.py, the only parser of dump output) and the cases, with
           per case the proof's results (`proof`: the dump lines it printed, its `# view-fields`) and the packing's variant values.
  oracle   every value both the view and the tally's facts report is compared (rules.md section 8 names the pairs), object by
           object number; a difference is a disagreement. A time whose debugfs rendering contradicts its own raw field (the tally
           finds those) goes to dump_self_inconsistent with its cause.
  proofs   catalog/ext4/proofs/<CASE-ID>.sh on copy a, for `subject` and `control`. A volume case (no `subject` in the view: the
         volume carries the form) has no control object; when e2fsck repaired copy c (exit 1 or 2), the proof's run on copy c is its control
         (`proof.control_from: "checked"`), so the proof must tell the state the checker undid from the subject's.
  reader   copy b, in the build VM (vmjob.py read): mounted read-write with the build's mount options; each subject read;
           the VM's kernel log decides warn-continue (rules.md section 3).
  checker  copy c: `e2fsck -f -y` on the host, its exit mapped by rules.md section 3, and the reader keys of the view after it (in
           the VM) diffed with the view before under /cases/<CASE-ID>/.
Writes images/ext4/<slug>.view.jsonl, .dump.txt, .tally.json, .manifest.json (the index: no cases, no machine names, no times; its
dependencies the external tools, which a view's `driver` and a dump's `tool` name) and .corpus-work/ext4/observe/<slug>.observation.json,
and .corpus-work/ext4/observe/<slug>.registry.md: the registry rows (rules.md section 8) of every scoped key in the view. As its
last step it validates the files it wrote against their schemas (fixturelib.validate_written); --no-validate leaves that to the
caller that validates them with the rest (regen-fixture.py).

Prints one line. Exit 0 when observed, 1 when a step failed, 2 when it could not run.
"""
import argparse
import datetime
import hashlib
import json
import platform
import re
import shutil
import subprocess
import sys
import traceback
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import envlib as el  # noqa: E402
sys.path.insert(0, str(el.COMMON))
import fixturelib as fl  # noqa: E402
import tally as tl  # noqa: E402
import tally_ext4 as tx  # noqa: E402
if (Path(__file__).resolve().parent / "vmjob.py").is_file():  # a staged vmjob.py beside a staged observe.py
    el.VMJOB = Path(__file__).resolve().parent / "vmjob.py"

FL_USER_VISIBLE = 0x705BDFFF  # linux fs/ext4/ext4.h EXT4_FL_USER_VISIBLE: what FS_IOC_GETFLAGS reports
KEY_ORDER = ["path", "name_raw", "type", "size", "mode_octal", "owner", "nlink", "object", "mtime", "atime", "ctime",
             "btime", "xattrs", "target", "content", "category", "errors"]

# The registry text of the view's scoped keys (rules.md section 8): key -> (meaning, kind, encoding, source). Every key of the view
# comes from the driver; the dump's values are the tally's facts (catalog/ext4/facts.md).
META = {
    "ext4:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask)", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "ext4:blocks": ("Entry: statx stx_blocks; pairs with the fact ext4:inode.blockcount", "number", "512-byte units", "reader"),
    "ext4:blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "ext4:rdev": ("Entry: statx rdev major and minor, for a device node; null otherwise", "number", "[major, minor]", "reader"),
    "ext4:flags": ("Entry: FS_IOC_GETFLAGS (i_flags masked by EXT4_FL_USER_VISIBLE); file and dir only, null otherwise; pairs with the facts ext4:inode.flag.*", "named", "list of EXT4_*_FL names without prefix and suffix, lowercase; unknown_0x<bit>", "reader"),
    "ext4:generation": ("Entry: FS_IOC_GETVERSION (i_generation); file and dir only; pairs with the fact ext4:inode.generation", "number", "u32", "reader"),
    "ext4:xflags": ("Entry: FS_IOC_FSGETXATTR fsx_xflags; file and dir only", "named", "list of FS_XFLAG_* names, lowercase", "reader"),
    "ext4:projid": ("Entry: FS_IOC_FSGETXATTR fsx_projid; file and dir only; pairs with the fact ext4:inode.projid", "number", "u32", "reader"),
    "ext4:fsx_extsize": ("Entry: FS_IOC_FSGETXATTR fsx_extsize; file and dir only", "number", "bytes", "reader"),
    "ext4:fsx_nextents": ("Entry: FS_IOC_FSGETXATTR fsx_nextents; file and dir only", "number", "count", "reader"),
    "ext4:fsx_cowextsize": ("Entry: FS_IOC_FSGETXATTR fsx_cowextsize; file and dir only", "number", "bytes", "reader"),
    "ext4:fiemap": ("Entry: FS_IOC_FIEMAP of the data; file and dir only; pairs with the leaves of the fact ext4:extent.tree", "object", "list of {logical, physical, length} in bytes with flags (FIEMAP_EXTENT_* names, lowercase)", "reader"),
    "ext4:fiemap_xattr": ("Entry: FS_IOC_FIEMAP with FIEMAP_FLAG_XATTR (the xattr storage); file and dir only; pairs with the fact ext4:inode.file_acl", "object", "as ext4:fiemap", "reader"),
    "ext4:statfs_bsize": ("Volume: statfs f_bsize; pairs with the fact ext4:sb.block_size", "number", "bytes", "reader"),
    "ext4:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "ext4:statfs_blocks": ("Volume: statfs f_blocks; pairs with the facts ext4:sb.block_count minus ext4:sb.overhead_clusters", "number", "blocks", "reader"),
    "ext4:statfs_bfree": ("Volume: statfs f_bfree; pairs with the sum of the fact ext4:bg.descriptors free_blocks", "number", "blocks", "reader"),
    "ext4:statfs_bavail": ("Volume: statfs f_bavail", "number", "blocks", "reader"),
    "ext4:statfs_files": ("Volume: statfs f_files; pairs with the fact ext4:sb.inode_count", "number", "inodes", "reader"),
    "ext4:statfs_ffree": ("Volume: statfs f_ffree; pairs with the sum of the fact ext4:bg.descriptors free_inodes", "number", "inodes", "reader"),
    "ext4:statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "ext4:statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "ext4:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount (ro,noload)", "named", "list of option words as the driver prints them", "reader"),
    "ext4:sysfs_errors_count": ("Volume: /sys/fs/ext4/<dev>/errors_count (s_error_count)", "number", "count", "reader"),
    "ext4:sysfs_lifetime_write_kbytes": ("Volume: /sys/fs/ext4/<dev>/lifetime_write_kbytes (s_kbytes_written plus this mount's writes)", "number", "KiB", "reader"),
    "ext4:sysfs_first_error_block": ("Volume: /sys/fs/ext4/<dev>/first_error_block (s_first_error_block)", "number", "block number, 0 for none", "reader"),
    "ext4:sysfs_first_error_errcode": ("Volume: /sys/fs/ext4/<dev>/first_error_errcode (s_first_error_errcode)", "number", "errno code, 0 for none", "reader"),
    "ext4:sysfs_first_error_func": ("Volume: /sys/fs/ext4/<dev>/first_error_func (s_first_error_func)", "text", "function name as stored", "reader"),
    "ext4:sysfs_first_error_ino": ("Volume: /sys/fs/ext4/<dev>/first_error_ino (s_first_error_ino)", "number", "inode number, 0 for none", "reader"),
    "ext4:sysfs_first_error_line": ("Volume: /sys/fs/ext4/<dev>/first_error_line (s_first_error_line)", "number", "source line", "reader"),
    "ext4:sysfs_first_error_time": ("Volume: /sys/fs/ext4/<dev>/first_error_time (s_first_error_time)", "number", "seconds since the epoch, 0 for none", "reader"),
    "ext4:sysfs_last_error_block": ("Volume: /sys/fs/ext4/<dev>/last_error_block (s_last_error_block)", "number", "block number, 0 for none", "reader"),
    "ext4:sysfs_last_error_errcode": ("Volume: /sys/fs/ext4/<dev>/last_error_errcode (s_last_error_errcode)", "number", "errno code, 0 for none", "reader"),
    "ext4:sysfs_last_error_func": ("Volume: /sys/fs/ext4/<dev>/last_error_func (s_last_error_func)", "text", "function name as stored", "reader"),
    "ext4:sysfs_last_error_ino": ("Volume: /sys/fs/ext4/<dev>/last_error_ino (s_last_error_ino)", "number", "inode number, 0 for none", "reader"),
    "ext4:sysfs_last_error_line": ("Volume: /sys/fs/ext4/<dev>/last_error_line (s_last_error_line)", "number", "source line", "reader"),
    "ext4:sysfs_last_error_time": ("Volume: /sys/fs/ext4/<dev>/last_error_time (s_last_error_time)", "number", "seconds since the epoch, 0 for none", "reader"),
}


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def ns_of_iso(s):
    m = re.match(r"^(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)\.(\d{9})Z$", s)
    t = datetime.datetime(*(int(m.group(i)) for i in range(1, 7)), tzinfo=datetime.timezone.utc)
    return int((t - datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc)).total_seconds()) * 10 ** 9 + int(m.group(7))


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def git_blob(path):
    data = Path(path).read_bytes()
    return hashlib.sha1(b"blob %d\0" % len(data) + data).hexdigest()[:7]


def flag_bits(names):
    table = {n: bit for bit, n in tx.INODE_FLAGS}
    return sum(table.get(n, int(n[len("unknown_"):], 16) if n.startswith("unknown_0x") else 0) for n in names)


def inode_flags(facts):
    """The inode's flag names from its facts (ext4:inode.flag.<name>), in bit order."""
    names = {k[len("ext4:inode.flag."):] for k in facts if k.startswith("ext4:inode.flag.")}
    return tx.flag_names(flag_bits(names))


def time_ns(facts, t):
    """A time fact in nanoseconds (the seconds fact plus the nanoseconds of its _extra word), or None."""
    sec = facts.get("ext4:inode." + t)
    if sec is None:
        return None
    return sec * 10 ** 9 + ((facts.get(f"ext4:inode.{t}_extra") or 0) >> 2)


# ---- dump ------------------------------------------------------------------------------------------------------------------------

def run_dump(img, numbers, cmdfile):
    """The raw dump text: dumpe2fs, then debugfs `stat <N>` and `ex <N>` of each object number the view shows."""
    env = el.tool_env()
    cwd = img.parent
    # A tool that exits nonzero on a damaged volume (dumpe2fs exit 1 when the journal inode is missing, EXT4-JOURNAL-082) still
    # printed what it could: the dump records it with the exit code; only a tool that printed nothing at all fails observe
    r = subprocess.run([el.e2fs("dumpe2fs"), img.name], cwd=cwd, env=env, capture_output=True, text=True)
    if r.returncode != 0 and not r.stdout.strip():
        raise el.Fatal(f"dumpe2fs exit {r.returncode}: {r.stderr.strip()[-200:]}")
    parts = [f"$ dumpe2fs {img.name}\n" + r.stderr + r.stdout + (f"# exit {r.returncode}\n" if r.returncode else "")]
    Path(cmdfile).write_text("".join(f"stat <{n}>\nex <{n}>\n" for n in sorted(set(numbers))), encoding="utf-8")
    # through the tally part's runner: a `stat` whose block map loops (a map block repeating its own chain) is cut there, and
    # debugfs goes on from the next command, instead of printing the loop without end (EXT4-INV-BLOCKMAP-003)
    cmds = [c for n in sorted(set(numbers)) for c in (f"stat <{n}>", f"ex <{n}>")]
    out, err, rc, cut = tx.debugfs_text(img.name, cmds, env, cwd=cwd)
    out, err = out.decode("utf-8", "replace"), err.decode("utf-8", "replace")
    if rc != 0 and not (out + err).strip():
        raise el.Fatal(f"debugfs exit {rc}")
    parts.append(f"$ debugfs -f {Path(cmdfile).name} {img.name}\n" + err + out + (f"# exit {rc}\n" if rc else "")
                 + "".join(f"# {cmds[i]}: the block map repeats {m['level']} block {m['block']} of its chain {m['chain']}; "
                           "the listing is cut there and debugfs ran again from the next command\n" for i, m in sorted(cut.items())))
    return "".join(x if x.endswith("\n") else x + "\n" for x in parts)


# ---- the second oracle -----------------------------------------------------------------------------------------------------------

def leaves_bytes(tree, bs):
    if not tree:
        return []
    out = []
    for r in tree:
        if r["level"] == r["depth"] and r["physical"][1] is not None:
            out.append((r["logical"][0] * bs, r["physical"][0] * bs, r["length"] * bs, "uninit" in r["flags"]))
    return out


def oracle(lines, objects, vol, bs):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `objects`: {object number: its
    facts}; `vol`: the view's volume record and the volume facts in one dict."""
    dis = []

    def differ(path, fact, view, dump):
        if view != dump:
            dis.append({"path": path, "fact": fact, "view": view, "dump": dump})

    differ("/", "label", vol.get("label"), vol.get("ext4:sb.filesystem_volume_name"))
    differ("/", "uuid", vol.get("uuid"), vol.get("ext4:sb.filesystem_uuid"))
    differ("/", "block_size", vol.get("ext4:statfs_bsize"), vol.get("ext4:sb.block_size"))
    differ("/", "inode_count", vol.get("ext4:statfs_files"), vol.get("ext4:sb.inode_count"))
    groups = vol.get("ext4:bg.descriptors") or []
    differ("/", "free_inodes", vol.get("ext4:statfs_ffree"), sum(g.get("free_inodes") or 0 for g in groups))
    # on bigalloc the group free counts and the overhead are clusters; statfs reports blocks (fs/ext4/super.c ext4_statfs, EXT4_C2B)
    ratio = (vol.get("ext4:sb.cluster_size") or bs) // bs if bs else 1
    differ("/", "free_blocks", vol.get("ext4:statfs_bfree"), sum(g.get("free_blocks") or 0 for g in groups) * ratio)
    if vol.get("ext4:sb.block_count") is not None and vol.get("ext4:sb.overhead_clusters") is not None:
        differ("/", "data_blocks", vol.get("ext4:statfs_blocks"),
               vol["ext4:sb.block_count"] - vol["ext4:sb.overhead_clusters"] * ratio)
    for line in lines:
        p = line["path"]
        f = objects.get(line.get("object"))
        if f is None:
            dis.append({"path": p, "fact": "stat", "view": "present", "dump": "no debugfs stat of its object"})
            continue
        g = lambda k: f.get("ext4:inode." + k)  # noqa: E731
        flags = inode_flags(f)
        differ(p, "type", line["type"], g("type"))
        differ(p, "permissions", int(line["mode_octal"], 8) & 0o7777, g("mode") & 0o7777)
        differ(p, "uid", line["owner"]["uid"], g("uid"))
        differ(p, "gid", line["owner"]["gid"], g("gid"))
        # without its key the driver reports an encrypted symlink's size and target in their no-key encoded form
        # (fs/crypto/hooks.c fscrypt_symlink_getattr, fscrypt_get_symlink), not the stored ciphertext
        nokey_link = line["type"] == "symlink" and "encrypt" in flags
        if not nokey_link:
            differ(p, "size", line["size"], g("size"))
        differ(p, "nlink", line["nlink"], g("links"))
        # the driver never lists system.data, the inline-data attribute (no xattr handler for index 7, fs/ext4/xattr.c
        # ext4_xattr_handler_map), and reports at least the sectors of i_size for an inline-data inode so tools do not think
        # it sparse; regular files only (fs/ext4/inode.c ext4_file_getattr: stat->blocks += (stat->size + 511) >> 9)
        inline = "inline_data" in flags
        # the driver hides the encryption context too (index 9, name "c": no handler), and hands out a POSIX ACL in the
        # userspace posix_acl_xattr form, not the on-disk ext4_acl form debugfs measures (fs/ext4/acl.c): names only for those
        encrypted = "encrypt" in flags
        # a value the driver refused (getxattr in the line's errors, value null): its name is compared, not its length
        acl = ("system.posix_acl_access", "system.posix_acl_default")
        refused = {k for k, v in (line["xattrs"] or {}).items() if v is None}
        differ(p, "xattrs", {k: (None if k in acl or v is None else v["bytes"]) for k, v in (line["xattrs"] or {}).items()},
               {k: (None if k in acl or k in refused else v["bytes"]) for k, v in (g("xattrs") or {}).items()
                if not (inline and k == "system.data") and not (encrypted and k == "c")})
        blockcount = g("blockcount")
        if blockcount is not None and "huge_file" in flags:
            blockcount *= bs // 512
        if blockcount is not None and inline and line["type"] == "file" and isinstance(line.get("size"), int):
            blockcount += (line["size"] + 511) >> 9
        differ(p, "blocks", line["ext4:blocks"], blockcount)
        if line["ext4:flags"] is not None:
            differ(p, "flags", line["ext4:flags"], tx.flag_names(flag_bits(flags) & FL_USER_VISIBLE))
            differ(p, "generation", line["ext4:generation"], g("generation"))
            # a 128-byte inode has no i_projid (debugfs prints no `Project:`); the driver reports the default project 0 for it
            # (fs/ext4/inode.c ext4_iget: EXT4_DEF_PROJID when the field does not fit)
            if not (g("projid") is None and line["ext4:projid"] == 0):
                differ(p, "projid", line["ext4:projid"], g("projid"))
        tree = f.get("ext4:extent.tree")
        if line["ext4:fiemap"] is not None and tree:
            fm = [(e["logical"], e["physical"], e["length"], "unwritten" in e["flags"]) for e in line["ext4:fiemap"]]
            differ(p, "extents", fm, leaves_bytes(tree, bs))
        # with attributes in the inode body FIEMAP_FLAG_XATTR maps only that area (fs/ext4/extents.c ext4_iomap_xattr_fiemap):
        # the external block is compared only when the driver reported no in-inode area
        if line["ext4:fiemap_xattr"] is not None and g("file_acl") \
                and not any("data_inline" in e["flags"] for e in line["ext4:fiemap_xattr"]):
            blk = [e["physical"] for e in line["ext4:fiemap_xattr"] if "data_inline" not in e["flags"]]
            differ(p, "xattr_block", blk, [g("file_acl") * bs])
        if line["type"] == "symlink" and g("fast_link_dest") is not None and line["target"] is not None and not nokey_link:
            differ(p, "target", line["target"], g("fast_link_dest"))
        for view_key, t in (("mtime", "mtime"), ("atime", "atime"), ("ctime", "ctime"), ("btime", "crtime")):
            ns = time_ns(f, t)
            if ns is not None:
                differ(p, view_key, line[view_key], tx.iso_ns(ns))
    return dis


def ordered(line):
    out = {k: line[k] for k in KEY_ORDER if k in line}
    out.update({k: line[k] for k in sorted(line) if k not in out})
    return out


# ---- proofs, checker -------------------------------------------------------------------------------------------------------------

def run_proof(case, img, obj):
    """The case's proof on `img` (exit code, output lines); (None, []) for a case without one: a fixture built through the log has
    no proofs, its tally (tools/corpus/common/tally.py) says which cases it holds."""
    if not (el.PROOFS / f"{case}.sh").is_file():
        return None, []
    env = el.tool_env()
    env.update({"IMG": str(img), "OBJ": obj})
    r = subprocess.run(["bash", str(el.PROOFS / f"{case}.sh")], env=env, capture_output=True, text=True)
    return r.returncode, [x for x in r.stdout.splitlines() if x.strip()]


def view_fields(case):
    if not (el.PROOFS / f"{case}.sh").is_file():
        return []
    m = re.search(r"^# view-fields:(.*)$", (el.PROOFS / f"{case}.sh").read_text(encoding="utf-8"), re.M)
    return m.group(1).split() if m else []


def checker_word(exit_code, before, after, case):
    prefix = f"/cases/{case}/"
    pick = lambda ls: [json.dumps(x, sort_keys=True) for x in ls if x.get("path", "").startswith(prefix)]  # noqa: E731
    if exit_code == 0:
        return "no-change"
    if exit_code in (1, 2):
        return "fix-no-loss" if pick(before) == pick(after) else "fix-discards-data"
    if exit_code == 4:
        return "report-only"
    return "abort"


def registry_rows(keys):
    rows = []
    for k in sorted(keys):
        meaning, kind, enc, src = META.get(k) or ("(not described)", "text", "", "reader")
        if "|" in meaning + enc:
            raise el.Fatal(f"registry row {k}: a '|' would split the table")
        rows.append(f"| `{k}` | {meaning} | `{kind}` | {enc} | `{src}` |")
    return "\n".join(rows) + "\n"


# ---- main ------------------------------------------------------------------------------------------------------------------------

def fixture_image(folder, slug):
    """The fixture's `image` file in the store: its own <slug>-img0.vhdx, or the shared image its manifest names (a fixture that
    reads another fixture's image, written by new-fixture.py --shares)."""
    man = folder / f"{slug}.manifest.json"
    if man.is_file():
        for e in json.loads(man.read_text(encoding="utf-8")).get("images") or []:
            if isinstance(e, dict) and e.get("role") == "image" and fl.image_owner(e.get("file")) not in (None, slug):
                return fl.image_dir("ext4") / e["file"]
    return fl.image_dir("ext4") / f"{slug}-img0.{fl.CONTAINER}"


def observe(slug, packing, work, validate=True):
    folder = el.REPO / "images" / "ext4"
    img = fixture_image(folder, slug)
    if not img.is_file():
        raise el.Fatal(f"image not found: {img}")
    owner = fl.image_owner(img.name)   # the fixture that made the image: its slug is the content seed and the keys' seed
    shared = owner != slug
    keys_file = folder / f"{slug}.keys.json"
    keys_args = ["--keys", str(keys_file)] if keys_file.is_file() else []
    build = json.loads((folder / f"{slug}.build.json").read_text(encoding="utf-8"))
    made = json.loads((folder / f"{owner}.build.json").read_text(encoding="utf-8")) if shared else build
    cases = fl.aimed_cases(build) or fl.aimed_cases(made)   # a shared image's fixture reads the cases its owner aimed at
    opts = ",".join(fl.log_configuration(made)["mount"])
    variants, design = {}, False
    if packing and Path(packing).is_file():
        data = json.loads(Path(packing).read_text(encoding="utf-8"))
        design = data.get("slug") == owner   # a design file (build brief): no proofs, the tally says what the image holds
        for fx in data.get("fixtures", []):
            if fx.get("slug") == owner:
                variants = fx.get("variants") or {}
    if (el.REPO / "catalog" / "ext4" / "designs" / f"{owner}.json").is_file():
        design = True   # an image built through the log from a design: no proofs
    owner_tally = folder / f"{owner}.tally.json"
    if shared and owner_tally.is_file():   # the variant values the owner's image holds are this image's too
        for c, e in json.loads(owner_tally.read_text(encoding="utf-8")).get("cases", {}).items():
            if isinstance(e, dict) and e.get("variant") and not variants.get(c):
                variants[c] = e["variant"]
    wdir = Path(work) / slug
    if wdir.exists():
        shutil.rmtree(wdir)
    copies = {}
    # a stays as stored (the dump, the tally and the proofs read it); v is the view's: a read-only mount still writes (orphan
    # cleanup, an ext4_error's record), so the view never runs on the copy the dump tools read
    for k in ("a", "b", "c", "v"):
        (wdir / k).mkdir(parents=True)
        copies[k] = wdir / k / fl.work_name(img.name)   # the raw disk, <owner>-img0.dd
    before = sha256_file(img)   # the store file, a VHDX: the manifest's hash
    # a multi-file fixture's other files (<owner>-img1.vhdx: an external journal device), each with its role
    # (tally_ext4.SIBLING_ROLES); every copy folder gets them too, so each VM boot has them as /dev/vdb, ... (envlib.vm_job)
    siblings = [(p, tl.plugin("ext4").SIBLING_ROLES[i]) for i, p in enumerate(el.sibling_disks(img))]
    sib_hash = {p.name: sha256_file(p) for p, _ in siblings}
    for k in copies:   # a: each disk unpacked sparsely from its VHDX (fixturelib.unpack_image); b, c and v sparse copies of a
        for f in [img] + [p for p, _ in siblings]:
            dest = copies[k].parent / fl.work_name(f.name)
            if k == "a":
                fl.unpack_image(f, dest)
            else:
                subprocess.run(["cp", "--sparse=always", str(copies["a"].parent / dest.name), str(dest)], check=True)
    raw = {f.name: copies["a"].parent / fl.work_name(f.name) for f in [img] + [p for p, _ in siblings]}

    refused = None
    try:
        view = el.vm_job(copies["v"], ["view", "--seed", owner] + keys_args, work=wdir, label="vm-view")
    except el.Fatal as e:
        # a volume the driver refuses to mount (ext4-64k-encrypt: a block size above the page size with encrypt): the view is
        # the volume line alone, state `refused`; the kernel log says why (observation kernel_log.view); the reader word follows
        # from the read job's own mount (refuses), the checker word from the checked copy
        res = getattr(e, "result", None)
        if not res or not re.search(r"CalledProcessError: Command '\['mount'", res.get("error") or ""):
            raise
        refused = res["error"]
        view = dict(res, view=[], volume={"label": None, "uuid": None, "state": "refused"})
    lines, vdrv = view["view"], view["volume"]
    uname = view["uname"]
    dump_text = f"# fixture: {slug}\n" + run_dump(copies["a"], [x["object"] for x in lines if x.get("object") is not None],
                                                         wdir / "a" / "dump.cmds")   # an entry the driver could not stat has no object number
    vol = {"format": "ext4", "label": vdrv.pop("label"), "uuid": vdrv.pop("uuid"), "bytes": copies["a"].stat().st_size}
    vol.update(vdrv)
    lines.sort(key=lambda d: d["path"].encode("utf-8"))

    paths = {x["path"] for x in lines}
    obs_cases, proofs = {}, {}
    view_name, dump_name = f"{slug}.view.jsonl", f"{slug}.dump.txt"
    for c in cases:
        subj, ctrl = f"/cases/{c}/subject", f"/cases/{c}/control"
        if design:
            continue
        rc, out = run_proof(c, copies["a"], subj)
        obs_cases[c] = {"present": rc == 0 if rc is not None else None,
                        "proof": {"subject": rc, "control": run_proof(c, copies["a"], ctrl)[0] if ctrl in paths else None},
                        "proof_output": out}
        proof = {"contains": [x for x in out if x in dump_text][:3], "fields": view_fields(c)}
        proofs[c] = {k: v for k, v in proof.items() if v}
    # the view first: the tally names a case by the path the loaded view shows (an encrypted name by its view name)
    # written line by line: the view of a directory of millions of entries is gigabytes
    fl.write_lines(folder / view_name, (json.dumps(x, ensure_ascii=False) + "\n"
                                        for x in [{"fixture": slug, "volume": vol}] + [ordered(x) for x in lines]))
    tallied, tally_path, facts = tl.tally_fixture("ext4", slug, images=[(img, "image")] + siblings, proofs=proofs,
                                                  variants={c: variants.get(c) or {} for c in cases}, raw=raw)
    image_facts = facts[img.name]
    objects = {f["ext4:inode.number"]: f for f in image_facts["objects"] if "ext4:inode.number" in f}
    view_path = {x["object"]: x["path"] for x in lines}
    disagreements = oracle(lines, objects, dict(vol, **image_facts["volume"]), image_facts["volume"].get("ext4:sb.block_size")
                           or vol.get("ext4:statfs_bsize"))   # neither on a volume both refuse (a zeroed superblock magic)
    by_path = {f["path"]: n for n, f in objects.items()}
    selfinc = [dict(x, path=view_path.get(by_path.get(x["path"]), x["path"])) for x in image_facts["self_inconsistent"]]
    held = tl.held(tallied["cases"])
    if design:
        for c in cases:
            obs_cases[c] = {"present": c in held, "tally": tallied["cases"].get(c, {}).get("at"),
                            "proof": {"subject": None, "control": None}, "proof_output": []}

    read = el.vm_job(copies["b"], ["read", "--opts", opts] + [x for c in cases for x in ("--case", c)] + keys_args, work=wdir,
                     label="vm-read")
    words, reader_problems = read["words"], el.kernel_problems(read["dmesg"])
    if reader_problems:
        words = {c: ("warn-continue" if w == "reads-as-valid" else w) for c, w in words.items()}
    # an external journal: the checker is given the copy's journal device (else it looks the UUID up among the host's devices)
    jarg = ["-j", str(copies["c"].parent / fl.work_name(siblings[0][0].name))] \
        if siblings and siblings[0][1] == "journal" and "ext4:journal.external" in image_facts["volume"] else []
    unchecked = copies["c"].with_name(copies["c"].name + ".unchecked")   # what the checker started from, to see what it changed
    subprocess.run(["cp", "--sparse=always", str(copies["c"]), str(unchecked)], check=True)
    r = subprocess.run([el.e2fs("e2fsck"), "-f", "-y", *jarg, str(copies["c"])], env=el.tool_env(), capture_output=True, text=True)
    if r.returncode & 3 and not fl.same_content(copies["c"], unchecked):
        # a volume case has no control object; the checked copy is its control: the proof must fail where the checker undid it.
        # Only a repair (e2fsck exit 1 or 2) makes it one: a forced check of a clean volume rewrites s_mnt_count and s_lastcheck,
        # which changes the hash but undoes no case.
        for c in cases:
            if c in obs_cases and f"/cases/{c}/subject" not in paths and obs_cases[c]["proof"]["control"] is None \
                    and obs_cases[c]["proof"]["subject"] is not None:
                obs_cases[c]["proof"]["control"] = run_proof(c, copies["c"], f"/cases/{c}/subject")[0]
                obs_cases[c]["proof"]["control_from"] = "checked"
    after_error = None
    try:
        after = el.vm_job(copies["c"], ["view", "--seed", owner] + keys_args, work=wdir, label="vm-checked")["view"]
    except el.Fatal as e:   # the checker left a copy the driver will not mount (e2fsck 1.47.4 replaying fast commits under
        after, after_error = [], str(e)[-300:]   # metadata_csum): nothing of the cases is left, the checker word says so
    for c in cases:
        obs_cases.setdefault(c, {"present": None, "proof": {"subject": None, "control": None}, "proof_output": []})
        obs_cases[c]["reader"] = words.get(c, "refuses")
        obs_cases[c]["checker"] = checker_word(r.returncode, lines, after, c) if after_error is None or not r.returncode & 3 \
            else "fix-discards-data"
    after_hash = sha256_file(img)

    e = el.env()
    tools = {"observe": f".claude/skills/corpus-ext4/scripts/observe.py {git_blob(__file__)}",
             "vmjob": f".claude/skills/corpus-ext4/scripts/vmjob.py {git_blob(el.VMJOB)}", "e2fsprogs": e["e2fsprogs"][0]}
    observation = {"$schema": fl.schema_ref("observation", el.REPO / ".corpus-work" / "ext4" / "observe"), "fixture": slug,
                   "where": {"host": platform.node(), "route": "wsl2 qemu-kvm (.claude/skills/corpus-ext4/scripts/vm/vm-run.sh)",
                             "driver": f"linux {uname} (vm)", "tools": tools}, "timestamp": now(),
                   "images": {img.name: {"sha256_before": before, "sha256_after": after_hash},
                              **{p.name: {"sha256_before": sib_hash[p.name], "sha256_after": sha256_file(p)} for p, _ in siblings}},
                   "cases": obs_cases, "disagreements": disagreements, "dump_self_inconsistent": selfinc,
                   "kernel_log": {"view": el.kernel_problems(view["dmesg"]), "reader": reader_problems},
                   "checker_run": {"argv": ["e2fsck", "-f", "-y"] + (["-j", fl.work_name(siblings[0][0].name)] if jarg else [])
                                   + [copies["c"].name],
                                   "exit": r.returncode,
                                   "output": (r.stdout + r.stderr).splitlines()
                                   + ([f"(observe: the checked copy does not mount: {after_error})"] if after_error else [])}}
    view_entry = {"file": view_name, "reading": "loaded", "driver": "linux", "mount": ["ro", "noload"]}
    if keys_args:
        view_entry["keys"] = keys_file.name   # the view was read with the keys file's keys added
    fl.write_lines(folder / dump_name, [dump_text])   # a new file renamed over the old (a dump may be hundreds of MB)
    manifest = {"$schema": fl.schema_ref("manifest"), "fixture": slug, "catalog": "ext4",
                "images": [{"file": img.name, "role": "image", "container": fl.CONTAINER, "bytes": img.stat().st_size,
                            "sha256": after_hash}]
                + [{"file": p.name, "role": role, "container": fl.CONTAINER, "bytes": p.stat().st_size, "sha256": sha256_file(p)}
                   for p, role in siblings],
                "views": [fl.file_entry(folder / view_name, **{k: v for k, v in view_entry.items() if k != "file"})],
                "dumps": [fl.file_entry(folder / dump_name, tool="e2fsprogs")],
                "tally": [fl.file_entry(tally_path)],
                "dependencies": [
                    {"name": "e2fsprogs", "version": e["e2fsprogs"][0], "pin": f"v{e['e2fsprogs'][0]}", "role": "dump-tool"},
                    {"name": "linux", "version": uname, "pin": f"v{e['linux'][0]} (kernel.org tarball sha256 {e['linux'][1][:16]}...)",
                     "role": "driver"}]}
    fl.keep_published(manifest, folder / f"{slug}.manifest.json")   # what was published stays while the files are the same
    (folder / f"{slug}.manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8",
                                                  newline="\n")
    odir = el.REPO / ".corpus-work" / "ext4" / "observe"
    odir.mkdir(parents=True, exist_ok=True)
    (odir / f"{slug}.observation.json").write_text(json.dumps(observation, indent=2, ensure_ascii=False) + "\n",
                                                   encoding="utf-8", newline="\n")
    scoped = {k for x in [vol] + lines for k in x if ":" in k}
    (odir / f"{slug}.registry.md").write_text(registry_rows(scoped), encoding="utf-8", newline="\n")
    if validate:
        fl.validate_written([folder / view_name, folder / f"{slug}.manifest.json", tally_path, odir / f"{slug}.observation.json"]
                            + ([keys_file] if keys_args else []), "observe")
    present = sum(1 for v in obs_cases.values() if v["present"] or v["present"] is None)
    return (f"observe {slug}: {present}/{len(cases)} present, {len(held)} cases tallied, "
            f"{len(disagreements)} disagreement(s), {len(selfinc)} dump "
            f"self-inconsistenc(ies), {len(scoped)} scoped keys, e2fsck exit {r.returncode}, image "
            f"{'unchanged' if before == after_hash else 'CHANGED'}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("slug")
    ap.add_argument("--packing", default=str(el.REPO / "catalog" / "ext4" / "packing.json"))
    ap.add_argument("--work", default="/root/corpus-observe")
    ap.add_argument("--no-validate", action="store_true", help="leave the validation of the files written to the caller")
    a = ap.parse_args()
    try:
        print(observe(a.slug, a.packing, a.work, not a.no_validate))
        return 0
    except (el.Fatal, fl.Fatal, tl.Fatal) as e:
        print(f"observe {a.slug}: {e}")
        return 1
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as e:
        traceback.print_exc()   # where it failed: an I/O error on a sidecar of gigabytes names only the file
        print(f"error: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
