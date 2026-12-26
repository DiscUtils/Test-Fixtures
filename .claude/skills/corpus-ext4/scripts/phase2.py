"""ext4's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): e2fsprogs and the kernel driver, an
external journal device as the second disk, the dump, the second oracle over the tally's facts, and e2fsck's exit codes (rules.md
section 3). The host's part and the build VM's; imported, not run.
"""
import os
import re
import subprocess
from pathlib import Path

import formats
import tally_ext4 as tx

# The format time is pinned: mke2fs runs with E2FSPROGS_FAKE_TIME (e2fsprogs lib/ext2fs/initialize.c:133-135 sets fs->now from
# it; s_mkfs_time and s_lastcheck follow, initialize.c:227-228). Not for e2fsck: it would see the driver's later mount time as a
# time in the future and repair it (e2fsck/super.c:1340-1342). What the driver stamps is not pinned.
FORMAT_TIME = 1767225600   # 2026-01-01T00:00:00Z
FL_USER_VISIBLE = 0x705BDFFF  # linux fs/ext4/ext4.h EXT4_FL_USER_VISIBLE: what FS_IOC_GETFLAGS reports
# mke2fs as a host step only in its super-only form, `-S` (EXT4-JOURNAL-082: the superblock and group descriptors rewritten on an
# existing image, its inodes and data kept); any other mke2fs run would replace the image the earlier steps made.
SUPER_ONLY_TOOLS = ("mke2fs", "mkfs.ext4")
# What a `$FUSE2FS -- TOOL ...` host step may run on the image mounted by fuse2fs (tools/corpus/common/fusemount.py TOOLS)
FUSE_TOOLS = ("truncate", "touch", "mkdir", "rm", "rmdir", "mv", "ln", "chmod", "chown", "setfattr")
INODE_FLAGS = [  # linux fs/ext4/ext4.h EXT4_*_FL (as FS_IOC_GETFLAGS reports them)
    (0x1, "secrm"), (0x2, "unrm"), (0x4, "compr"), (0x8, "sync"), (0x10, "immutable"), (0x20, "append"), (0x40, "nodump"),
    (0x80, "noatime"), (0x100, "dirty"), (0x200, "comprblk"), (0x400, "nocompr"), (0x800, "encrypt"), (0x1000, "index"),
    (0x2000, "imagic"), (0x4000, "journal_data"), (0x8000, "notail"), (0x10000, "dirsync"), (0x20000, "topdir"),
    (0x40000, "huge_file"), (0x80000, "extents"), (0x100000, "verity"), (0x200000, "ea_inode"), (0x2000000, "dax"),
    (0x10000000, "inline_data"), (0x20000000, "projinherit"), (0x40000000, "casefold"), (0x80000000, "reserved")]
SYSFS = ("errors_count", "first_error_time", "first_error_ino", "first_error_block", "first_error_func", "first_error_line",
         "first_error_errcode", "last_error_time", "last_error_ino", "last_error_block", "last_error_func", "last_error_line",
         "last_error_errcode", "lifetime_write_kbytes")   # /sys/fs/ext4/<dev>/: the files that mirror superblock fields

# The registry text of the view's scoped keys (rules.md section 8): key -> (meaning, kind, encoding, source). Every key of the view
# comes from the driver; the dump's values are the tally's facts (catalog/ext4/facts.md).
REGISTRY = {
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


def debugfs_name(key, value):
    """An attribute name of the view as `debugfs stat` prints it: a backslash doubled, and a name with any byte that is not printable
    ASCII as hex bytes, each with a space after it."""
    raw = bytes.fromhex(value["name_raw"]) if value and value.get("name_raw") else key.encode("utf-8")
    return raw.decode("ascii").replace("\\", "\\\\") if all(32 <= b < 127 for b in raw) else "".join(f"{b:02x} " for b in raw)


def leaves_bytes(tree, bs):
    if not tree:
        return []
    out = []
    for r in tree:
        if r["level"] == r["depth"] and r["physical"][1] is not None:
            out.append((r["logical"][0] * bs, r["physical"][0] * bs, r["length"] * bs, "uninit" in r["flags"]))
    return out


def compare(lines, objects, vol, bs):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `objects`: {object number: its
    facts}; `vol`: the view's volume record and the volume facts in one dict."""
    dis = []

    def differ(path, fact, view, dump):
        if view != dump:
            dis.append({"path": path, "fact": fact, "view": view, "dump": dump})

    differ("/", "label", vol.get("label_raw") or vol.get("label"), vol.get("ext4:sb.raw_volume_name") or vol.get("ext4:sb.filesystem_volume_name"))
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
        listed = {debugfs_name(k, v): v and v["bytes"] for k, v in (line["xattrs"] or {}).items()}
        refused = {k for k, v in listed.items() if v is None}
        differ(p, "xattrs", {k: (None if k in acl else v) for k, v in listed.items()},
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
            differ(p, "target", line.get("target_raw") or line["target"], g("fast_link_dest_raw") or g("fast_link_dest"))
        for view_key, t in (("mtime", "mtime"), ("atime", "atime"), ("ctime", "ctime"), ("btime", "crtime")):
            ns = time_ns(f, t)
            if ns is not None:
                differ(p, view_key, line[view_key], tx.iso_ns(ns))
    return dis


# dmesg gives the lines without their level, so the source (v7.3) says which are problems: every line of the driver, jbd2, fscrypt, fs-verity, quota and
# the block layer but these. The first are what they log as information (KERN_INFO, KERN_NOTICE, KERN_DEBUG: fs/ext4/super.c, orphan.c, resize.c,
# extents.c, mballoc.c; fs/jbd2/recovery.c; fs/crypto/keysetup.c, block.c), the last what super.c warns of about a mount option, not about the volume. Of the VFS, only the lines that a damaged volume causes.
EXT4_INFORMS = (
    r"(?:un|re-)?mount(?:ed|ing) (?:filesystem )?[0-9a-f]{8}-", r"mounting ext[23] file system using the ext4 subsystem", r"\[EXT4 FS bs=", r"filesystem is read-only",
    r"recovery complete", r"INFO: recovery required", r"write access will be enabled during recovery", r"barriers disabled",
    r"orphan cleanup on readonly fs", r"\d+ orphan inodes? deleted", r"\d+ truncates? cleaned up", r"Skipping orphan cleanup", r"Errors on filesystem, clearing orphan list",
    r"initial error at time", r"last error at time", r"Using encoding defined by superblock", r"Supports \(experimental\) DIO atomic writes",
    r"Journaled quota options ignored", r"Quota format mount options ignored", r"external journal device major/minor numbers have changed", r"dax option not supported",
    r"resiz(?:ing|ed) (?:filesystem )?(?:from|to) ", r"Converting file system to meta_bg", r"extending last group", r"mballoc: ", r"inode #\d+: block \d+: len \d+: split block mapping",
    r"Ignoring (?:removed )?\S+ option", r"mounting with \"discard\" option", r"Test dummy encryption mode enabled", r"encrypted files will use data=ordered",
)
PROBLEM_LINES = (rf"EXT4-fs (?:warning|error)|EXT4-fs \(\S+\): (?!{'|'.join(EXT4_INFORMS)})|EXT4-fs: (?!The data=journal mount option is deprecated|file extents enabled|adding |added |extended )"
                 r"|JBD2: (?!Find incomplete commit block)|Aborting journal on device|jbd2_\w+: |journal block not found at offset"
                 r"|fscrypt(?: \([^)]*\))?: (?!\S+ using (?:implementation|blk-crypto)|\S+ \(pid \d+\) is setting )|fs-verity(?: \([^)]*\))?: (?!\S+ using implementation)"
                 r"|Quota error \(|VFS \(\S+\): Writes happened after quota was disabled|VFS: Lookup of .* would have caused loop|Buffer I/O error on dev|critical \w+ error, dev ")


def holds_log(facts):
    """Whether a mount of the volume replays something, from the tally's volume facts: the journal superblock's s_start is not 0.
    Only on a volume that ext4:journal.needs_recovery names (the needs_recovery feature, or that s_start). An external journal's
    superblock is no fact of the tally: the needs_recovery feature alone decides there.
    With s_start 0 jbd2 replays nothing, fast commits included (fs/jbd2/recovery.c jbd2_journal_recover returns before the passes
    that read them). The orphans do not count: the driver clears them in the mount of view_options too (`ro,noload` on a writable
    disk, fs/ext4/orphan.c ext4_orphan_cleanup), so with an empty log that view is the recovered one already."""
    if not facts.get("ext4:journal.needs_recovery"):
        return False
    return "ext4:journal.external" in facts or "ext4:sb.feature.has_journal" in facts and facts.get("ext4:jsb.journal_start") != 0


def not_recovered(sb, lines=None):
    """Why a mount without noload shows no finished recovery, or None. `sb`: the superblock's 1024 bytes, read while the volume is
    mounted. `lines`: the kernel log of a read-write mount, which keeps needs_recovery set, so there the driver's `recovery complete`
    line says it. A read-only mount clears the feature only after it has loaded the journal and gone through the orphans
    (fs/ext4/super.c ext4_mark_recovery_complete), and its line can be lost to the message rate limit."""
    if lines is not None:
        start = next((i for i, x in enumerate(lines) if formats.KMSG_MARK in x), -1)
        if not any(re.search(r"EXT4-fs \([^)]*\): recovery complete", x) for x in lines[start + 1:]):
            return "the kernel log has no `recovery complete`"
    elif int.from_bytes(sb[96:100], "little") & 0x4:   # INCOMPAT_RECOVER
        return "the needs_recovery feature is still set"
    if int.from_bytes(sb[232:236], "little") and not int.from_bytes(sb[58:60], "little") & 0x2:   # s_last_orphan; EXT4_ERROR_FS
        return "the orphan list still has entries"
    return None


class Ext4(formats.Format):
    ENV_FILE = "env.tsv"
    PACKAGES = ("e2fsprogs",)
    FORMAT_ENV = {"E2FSPROGS_FAKE_TIME": str(FORMAT_TIME)}
    FORMAT_ENV_NAMES = ("MKE2FS_FIRST_META_BG",)
    TOOL_ROWS = ("quota",)
    STEP_TOOLS = ("quotacheck", "quotaon", "quotaoff", "setquota")   # the quota package (corpus-base-setup): visible quota files
    HOST_TOOLS = ("tune2fs", "debugfs", "e2fsck", "resize2fs", "e2label") + SUPER_ONLY_TOOLS
    IMG_ALIASES = {"$JIMG": 1}
    POKE_DISKS = (1,)   # the journal device, which debugfs refuses to open (lib/ext2fs/openfs.c:297-300)
    DRIVER_CREATED = ("/", "/lost+found")
    ENTRY_VALUES = ("statx", "flags", "generation", "fsxattr", "fiemap", "fiemap_xattr")
    INODE_FLAGS = INODE_FLAGS
    EDIT_TOOLS = r"debugfs|poke\.py"
    KERNEL_PROBLEMS = PROBLEM_LINES
    # the record of errors, which e2fsck clears, and what has been written; statfs takes the tables off the size, by a count that e2fsck makes again
    VOLUME_RECOUNTED = tuple("ext4:sysfs_" + n for n in SYSFS) + ("ext4:statfs_blocks",)
    RUN_VALUES = ("ext4:sysfs_lifetime_write_kbytes",)   # the image's count plus what the recovering mount wrote
    CASE_FOLDERS = False   # many cases are a state of the volume or its journal, and their fixtures have no folder for them
    PLAIN_FLAGS = {t: ("-q", "-F") for t in ("mke2fs", "mkfs.ext2", "mkfs.ext3", "mkfs.ext4")}
    REGISTRY = REGISTRY

    # ---- environment and format
    def tool_env(self, prefixes):
        return {"MKE2FS_CONFIG": str(prefixes["e2fsprogs"] / "etc" / "mke2fs.conf")}

    def writer_env(self, prefixes):   # an older writer's own mke2fs.conf
        return self.tool_env(prefixes) if "e2fsprogs" in prefixes else {}

    def tool_version(self, el, package):
        """What the tool prints (`mkfs.ext4 -V` -> 'mke2fs 1.47.4 (6-Mar-2025)')."""
        r = subprocess.run([el.tool("mkfs.ext4"), "-V"], capture_output=True, text=True)
        words = ((r.stderr or r.stdout).strip().splitlines() or [""])[0].split()
        return words[1] if len(words) > 1 else "unknown"

    def devices(self, cfg):
        """configuration.journal_device {"format": [mke2fs, "-O", "journal_dev", ...], "size": "8M"}: the external journal device,
        attached by the image's `-J device=@LOOP@` (e2fsprogs attaches one only from a block device)."""
        jd = cfg.get("journal_device")
        if jd is None:
            return super().devices(cfg)
        if not isinstance(jd, dict) or not jd.get("format") or not jd.get("size"):
            raise formats.Fatal('configuration.journal_device: {"format": [mke2fs, "-O", "journal_dev", ...], "size": "8M"}')
        return [{"role": "journal", **jd}]

    def format_argv(self, tool, args):
        return super().format_argv(tool, ["-q", "-F", *args])

    def device_format_argv(self, tool, args, path, size):
        return [tool, "-q", "-F", *args, path, size]

    def geometry(self, el, img):
        """Features, block and inode size."""
        out = subprocess.run([el.tool("dumpe2fs"), "-h", str(img)], env=el.tool_env(), capture_output=True, text=True).stdout
        keys = ("Filesystem features", "Block size", "Inode size")
        return {k: v.strip() for k, _, v in (x.partition(":") for x in out.splitlines()) if k in keys}

    # ---- steps
    def step_argv(self, vm, argv):
        """$TUNE2FS ... $DEV: the online changes tune2fs (the design's writer's) makes through the kernel; no other file may be named."""
        if argv[0] != "$TUNE2FS":
            return None
        if any(a.startswith("/") and a != vm.DEV for a in argv[1:]) or vm.DEV not in argv[1:]:
            raise ValueError(f"$TUNE2FS names only {vm.DEV} ($DEV): {' '.join(argv)[:120]}")
        return [vm.tool("tune2fs")] + argv[1:]

    def host_argv(self, el, argv, step, img):
        shown = " ".join(argv)[:120]
        if argv[0] == "$FUSE2FS":   # `$FUSE2FS -- TOOL ARGS...`: TOOL runs on $IMG mounted by fuse2fs at @MNT (fusemount.py)
            if len(argv) < 3 or argv[1] != "--" or os.path.basename(argv[2]) not in FUSE_TOOLS:
                raise el.Fatal(f"host step $FUSE2FS: `$FUSE2FS -- TOOL ARGS...` with TOOL one of {', '.join(FUSE_TOOLS)} and "
                               f"@MNT for the mount point: {shown}")
            row = el.env().get("fuse2fs")
            if not row or len(row) < 2:
                raise el.Fatal(f"{el.ENV_TSV} has no fuse2fs row (corpus-base-setup setup-wsl-tools.sh builds it)")
            return ["python3", str(el.COMMON / "fusemount.py"), str(Path(row[1]) / "bin" / "fuse2fs"), str(img), "--"] + argv[2:]
        if argv[0] == "$OLDVM":   # `$OLDVM KERNEL JOBFILE $IMG`: the job file's lines run on the image under an older kernel (2.x)
            # or the arm64 guest with 64 KiB pages, whose userspace is the static oldinit alone (vm/oldvm.sh, the initramfs
            # route; WSL's glibc does not start on 2.6)
            route = len(argv) > 1 and (argv[1].startswith("2.") or argv[1].endswith("-arm64-64k"))
            if len(argv) != 4 or argv[3] != str(img) or not route or not Path(argv[2]).is_file():
                raise el.Fatal(f"host step $OLDVM: `$OLDVM 2.x|7.3-arm64-64k JOBFILE $IMG` (a job file in the repository): {shown}")
            if f"linux@{argv[1]}" not in el.env():
                raise el.Fatal(f"host step $OLDVM: {el.ENV_TSV} has no linux@{argv[1]} row")
            return ["sh", os.environ.get("CORPUS_OLDVM", str(el.TOOLS / "vm" / "oldvm.sh")), "--kernel", argv[1], "--job", argv[2],
                    argv[3]]
        return None

    def check_host_tool(self, el, tool, argv, step, img, loop, first):
        # mke2fs: its super-only form (-S), or, through $LOOPDEV, a volume other than the fixture's image attached to the journal
        # device (-J device=@LOOP@: a second user of an external journal, $IMG2 or the throwaway $OTHER)
        attach = bool(loop) and any("device=@LOOP@" in a for a in argv) and str(img) not in argv
        # a whole format of $IMG run as a non-root "user" (a writer that records who ran it, EXT4-OWNER-006): only as the design's
        # first step, so it replaces the empty volume prepare made before any step wrote to it (the VM steps after it make /cases)
        user_format = step.get("user") is not None and first and not loop and str(img) in argv
        whole = tool in SUPER_ONLY_TOOLS and "-S" not in argv[1:]
        # "reformat": true: a whole format of $IMG over the volume the earlier steps made (what a former format leaves behind)
        user_format = user_format or step.get("reformat") is True and not loop and str(img) in argv
        if whole and not attach and not user_format:
            raise el.Fatal(f"host step {tool}: only its super-only form (-S: superblock and descriptors rewritten, data kept), or "
                           "through $LOOPDEV with -J device=@LOOP@ on another file than $IMG, or a format of $IMG as a \"user\" "
                           "in the design's first step, or in a step with \"reformat\": true")
        super().check_host_tool(el, tool, argv, step, img, loop, first)
        # as prepare.py runs the format: its fixed time and the writer's own mke2fs.conf
        return {**self.FORMAT_ENV, **el.writer_env()} if whole and user_format else {}

    # ---- the driver
    def view_options(self, mount):
        return ["ro", "noload"]

    def replayed_options(self, facts, mount):
        """A mount without noload, which replays the journal; the external journal still named. Read-only,
        but read-write (with noatime, so that the view's reads change no time) on a volume whose journal superblock has fast commits
        (an external journal's is no fact: the volume's own feature there): there v7.3 cannot
        replay on a read-only mount, since the replay of a link or of a range starts a handle, which a read-only superblock refuses
        (fs/ext4/ext4_jbd2.c ext4_journal_check_start: EROFS, "error loading journal"). The copy takes the writes.
        No other option of the build's mount but data=journal (below): what is replayed, and how it is checked, the journal superblock says.
        No REPLAY_LINES goes with this: the driver says `recovery complete` of every volume with the needs_recovery feature, also
        one that held nothing."""
        if not holds_log(facts):
            return None
        # the journal's feature, not the volume's alone: without it the log holds no fast commit to replay, and ro is enough
        external = "ext4:journal.external" in facts
        fast = "ext4:jsb.feature.journal_fast_commit" in facts or external and "ext4:sb.feature.fast_commit" in facts
        # the volume's feature without the journal's: after the replay the driver sets it in the journal, and refuses the mount when the log has
        # no room for the area (fs/jbd2/journal.c jbd2_journal_initialize_fast_commit: under 1024 blocks left). data=journal, with which such a
        # volume was written, switches fast commits off
        plain = "ext4:sb.feature.fast_commit" in facts and not fast and "data=journal" in mount
        return [*(["rw", "noatime"] if fast else ["ro"]), *(["data=journal"] if plain else []),
                *(o for o in mount if o.startswith(("journal_path=", "journal_dev=")))]

    def volume_values(self, vm):
        options = vm.super_options() or []
        if b"norecovery" not in options:   # opened to replay its log
            with open(vm.DEV, "rb") as f:
                f.seek(1024)
                why = not_recovered(f.read(1024), vm.kernel_log() if b"rw" in options else None)
            if why:
                raise formats.Fatal(f"the volume was mounted without noload, and {why}: no recovery ran")
        out = {}
        for n in SYSFS:
            val = vm.read_text(Path(f"/sys/fs/ext4/{vm.DEVNAME}") / n)
            if n.endswith("_func"):
                out["ext4:sysfs_" + n] = val or None
            else:
                out["ext4:sysfs_" + n] = int(val) if val not in (None, "") and val.lstrip("-").isdigit() else None
        return out

    # ---- dump, oracle, checker
    def dump(self, el, img, others, numbers, cmdfile):
        """The raw dump text: dumpe2fs, then debugfs `stat <N>` and `ex <N>` of each object number the view shows."""
        env = el.tool_env()
        cwd = img.parent
        # A tool that exits nonzero on a damaged volume (dumpe2fs exit 1 when the journal inode is missing, EXT4-JOURNAL-082) still
        # printed what it could: the dump records it with the exit code; only a tool that printed nothing at all fails observe
        r = subprocess.run([el.tool("dumpe2fs"), img.name], cwd=cwd, env=env, capture_output=True, text=True)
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

    def oracle(self, lines, facts, volume):
        objects = {f["ext4:inode.number"]: f for f in facts["objects"] if "ext4:inode.number" in f}
        return compare(lines, objects, dict(volume, **facts["volume"]), facts["volume"].get("ext4:sb.block_size")
                       or volume.get("ext4:statfs_bsize"))   # neither on a volume both refuse (a zeroed superblock magic)

    def check(self, el, img, others, volume):
        """`e2fsck -f -y`: exit 0 clean, 1 and 2 repaired, 4 errors left, anything else no verdict."""
        # an external journal: the checker is given the copy's journal device (else it looks the UUID up among the host's devices)
        journal = ["-j", str(others[0][0])] if others and others[0][1] == "journal" and "ext4:journal.external" in volume else []
        run = el.run_tool([el.tool("e2fsck"), "-f", "-y", *journal, img],
                          shown=["e2fsck", "-f", "-y", *(["-j", others[0][0].name] if journal else []), img.name])
        return {"runs": [run], "state": {0: "clean", 1: "fixed", 2: "fixed", 4: "report-only"}.get(run["exit"], "abort"),
                "repaired": bool(run["exit"] & 3)}


FORMAT = Ext4()
