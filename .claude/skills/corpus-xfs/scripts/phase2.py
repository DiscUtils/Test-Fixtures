"""XFS's part of the build engine (tools/corpus/phase2/formats.py says what each name is for): xfsprogs and the kernel driver, an
external log and a realtime device as the other disks, the view (norecovery, or, of a dirty log, what a normal mount gives after it
replayed the log), the dump, the second oracle over the tally's facts, and xfs_repair's exit codes (rules.md
section 3). The host's part and the build VM's; imported, not run.
"""
import json
import os
import re
import shutil
import struct
import subprocess
from pathlib import Path

import formats
import tally_xfs
import xfs_disk as xd

HERE = Path(__file__).resolve().parent
# The format's times and inode generations are pinned: libfrog/util.c:80 (current_fixed_time) and :173 (get_deterministic_seed) of
# xfsprogs 7.3.0. What the driver stamps is not pinned.
FORMAT_TIME = 1767225600   # 2026-01-01T00:00:00Z
DEVICE_OPTIONS = {"log": ("logdev", "-l"), "realtime": ("rtdev", "-r")}   # role: (mount option, xfs_repair's option)

# The lines of the driver's log that say nothing about the volume (v7.3 fs/xfs, every xfs_notice, xfs_info and xfs_warn read): the
# mount and unmount lines, a finished recovery (its start is reported), a quotacheck, the quota flags of a volume that is mounted without
# its quota option (view_options leaves it out; xfs_mountfs), the zone counts, and the deprecation of
# v4 and ascii-ci, which every such volume gets. Every other line of the driver is a problem line, so a message nobody foresaw is
# reported. The console text has no level.
QUIET = (r"resetting quota flags|Mounting V[45] [Ff]ilesystem\b|Ending clean mount|Starting recovery |Ending recovery |Unmounting Filesystem\b|Quotacheck needed: Please wait"
         r"|Quotacheck: Done|\d+ zones of \d+ blocks |limiting open zones to |Deprecated V4 format \(crc=0\) will not be supported"
         r"|Deprecated ASCII case-insensitivity feature \(ascii-ci=1\) will not be supported|EXPERIMENTAL "
         r"|User initiated shutdown received\.|\w+ I/O Error \(0x[0-9a-f]+\) detected at xfs_fs_goingdown\+"
         r"|Please unmount the filesystem and rectify the problem\(s\)")   # the crash step's ioctl

IO_QUIET = {"fsync", "fdatasync", "sync", "syncfs", "s", "chattr", "lsattr", "chproj", "lsproj", "extsize", "cowextsize", "label", "resvsp", "bmap", "fiemap",
            "stat", "statx", "pread", "seek", "freeze", "thaw", "shutdown", "sleep", "dedupe", "utimes", "scrub", "repair", "mmap", "madvise"}


def io_steps(argv, path):
    """What the commands of an `xfs_io` step do to its file's bytes (contents.py's operations; xfsprogs v7.3.0 io/). A command that is
    neither here nor in IO_QUIET is el.Fatal: its bytes could not be told."""
    import contents
    import envlib as el

    def number(x):
        m = re.fullmatch(r"(\d+|0x[0-9a-f]+)([kmgt]?)", x.lower())
        if not m:
            raise el.Fatal(f"xfs_io: the content cannot be told: {x} is no plain number")
        return int(m[1], 0) << {"": 0, "k": 10, "m": 20, "g": 30, "t": 40}[m[2]]

    commands, flags, rest, it = [], set(), [], iter(argv[1:])
    for a in it:
        if a == "-c":
            commands.append(next(it))
        elif a.startswith("-"):
            flags |= set(a[1:])
        else:
            rest.append(a)
    if len(rest) != 1 or path(rest[0]) is None:
        raise el.Fatal(f"xfs_io: one file under $MOUNT, last: {' '.join(argv)[:160]}")
    f = path(rest[0])
    if f == "/":
        changes = [c for c in commands if c.split()[0] not in IO_QUIET | {"resblks"}]
        if changes:
            raise el.Fatal(f"xfs_io on the mount point: {changes[0]}")
        return []
    out = ([("grow", f, 0)] if "f" in flags else []) + ([("size", f, 0)] if "t" in flags else [])
    for c in commands:
        word, *args = c.split()
        if word in IO_QUIET:
            continue
        if word == "pwrite":
            o, (off, ln) = contents.options(args, "Ab:BCdDf:Fi:NqRs:OS:uUV:wWZ:")
            if {"-i", "-F", "-B", "-R"} & set(o):
                raise el.Fatal(f"xfs_io: the content cannot be told: {c}")
            value = int(o.get("-S", "0xcd"), 0) & 0xFF
            out += [("byte", f, [(number(off), number(ln))], value, f"the byte {value:#04x}, repeated")]
        elif word == "truncate" and len(args) == 1:
            out += [("size", f, number(args[0]))]
        elif word in ("falloc", "fpunch", "fzero", "fcollapse", "finsert", "allocsp", "unresvsp", "funshare"):
            keep, nums = "-k" in args, [number(a) for a in args if a != "-k"]
            if len(nums) != 2 or word == "allocsp":
                raise el.Fatal(f"xfs_io: the content cannot be told: {c}")
            out += {"falloc": [] if keep else [("grow", f, sum(nums))], "fpunch": [("zero", f, [tuple(nums)])], "unresvsp": [("zero", f, [tuple(nums)])],
                    "fzero": [("zero", f, [tuple(nums)])] + ([] if keep else [("grow", f, sum(nums))]), "fcollapse": [("cut", f, *nums)],
                    "finsert": [("insert", f, *nums)], "funshare": []}[word]
        elif word == "swapext" and len(args) == 1 and path(args[0]):   # the two files exchange all their bytes
            other, aside = path(args[0]), f + " (swapext)"
            out += [("copy", f, aside), ("copy", other, f), ("copy", aside, other), ("remove", aside)]
        elif word in ("reflink", "copy_range") and args and path(args[-1] if word == "copy_range" else args[0]):
            if word == "reflink" and len(args) == 1:
                out += [("copy", path(args[0]), f)]
            elif word == "reflink" and len(args) == 4:
                a, b, n = (number(x) for x in args[1:])
                out += [("clone", path(args[0]), f, a, b, n)]
            else:
                raise el.Fatal(f"xfs_io: the content cannot be told: {c}")
        else:
            raise el.Fatal(f"xfs_io: phase2.py io_steps does not know what {word} does to the file's bytes: {c}")
    return out


def recovery(lines, options, dirty=False):
    """The driver's log recovery lines of this mount, without time and device, or None. A volume is opened without norecovery only when
    replayed_options says so, so such a mount without a finished recovery is an error, not a reading, unless the driver calls the log clean
    (a structure ahead of a clean log; mounted_check's `dirty` allows no clean one)."""
    start = max((i for i, x in enumerate(lines) if formats.KMSG_MARK in x), default=None)
    if start is None:
        raise formats.Fatal("the kernel log has lost the job's mark: whether the driver replayed the log cannot be told")
    found = [m.group(1) for x in lines[start + 1:] for m in [re.search(r"XFS \([^)]*\): ((?:Starting|Ending) recovery .*)", x)] if m]
    if "norecovery" not in options and [x.split()[0] for x in found] != ["Starting", "Ending"] \
            and (dirty or found or not any("Ending clean mount" in x for x in lines[start + 1:])):
        raise formats.Fatal(f"the log is dirty, but this mount did not replay it: recovery lines {found}")
    return found or None


def replays(facts):
    """True when a normal mount replays the log as it lies (the tally's xfs:log.state): also a state nobody has named. A volume whose superblock
    the tally cannot follow has no state: when the driver reads it all the same, its objects are missing from the dump, which is loud."""
    return facts.get("xfs:log.state", "clean") not in ("clean", "zeroed")


# what `xfs_repair -n` prints of a sound volume; every other line is a finding
REPAIR_QUIET = (r"\s*- |Phase \d+ - |No modify flag set, |Cannot get host filesystem geometry|Repair may fail if there is a sector size mismatch between"
                r"|the image and the host filesystem|\s*$")
V1_REFUSAL = "V1 inodes unsupported"   # what xfs_repair says of a volume without the NLINK bit before it exits 1

GEOM_FLAGS = [(1 << i, n) for i, n in ((0, "attr"), (1, "nlink"), (2, "quota"), (3, "ialign"), (4, "dalign"), (5, "shared"),
              (6, "extflg"), (7, "dirv2"), (8, "logv2"), (9, "sector"), (10, "attr2"), (11, "projid32"), (12, "dirv2ci"),
              (14, "lazysb"), (15, "v5sb"), (16, "ftype"), (17, "finobt"), (18, "spinodes"), (19, "rmapbt"), (20, "reflink"),
              (21, "bigtime"), (22, "inobtcnt"), (23, "nrext64"), (24, "exchange_range"), (25, "parent"), (26, "metadir"),
              (27, "zoned"))]   # libxfs/xfs_fs.h:225-252 XFS_FSOP_GEOM_FLAGS_*
GEOM = ("blocksize", "rtextsize", "agblocks", "agcount", "logblocks", "sectsize", "inodesize", "imaxpct", "datablocks", "rtblocks",
        "rtextents", "logstart", "uuid", "sunit", "swidth", "version", "flags", "logsectsize", "rtsectsize", "dirblocksize", "logsunit",
        "sick", "checked", "rgextents", "rgcount", "rtstart", "rtreserved")   # struct xfs_fsop_geom
GEOM_FMT = "<8I4Q16s12I2Q112x"
BULKSTAT_FMT = "<4Q4q4I4I4I3I2H4HQ48x"   # struct xfs_bulkstat (libxfs/xfs_fs.h)
GEOM_SB = {"blocksize": "blocksize", "agblocks": "agblocks", "agcount": "agcount", "logblocks": "logblocks", "sectsize": "sectsize",
           "inodesize": "inodesize", "imaxpct": "imax_pct", "datablocks": "dblocks", "rtblocks": "rblocks", "rtextents": "rextents",
           "logstart": "logstart"}   # geometry field: the superblock field it must equal


def ioc(direction, nr, size):
    return direction << 30 | size << 16 | ord("X") << 8 | nr


IOC_FSGEOMETRY, IOC_FSCOUNTS = ioc(2, 126, struct.calcsize(GEOM_FMT)), ioc(2, 113, 32)
IOC_AG_GEOMETRY, IOC_RTGROUP_GEOMETRY, IOC_BULKSTAT = ioc(3, 61, 128), ioc(3, 65, 128), ioc(2, 127, 64)

# The registry text of the view's scoped keys (rules.md section 8): key -> (meaning, kind, encoding, source). Every key of the view
# comes from the driver; the bytes' own values are the tally's facts (catalog/xfs/facts.md).
REGISTRY = {
    "xfs:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask)", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "xfs:blocks": ("Entry: statx stx_blocks (di_nblocks and delayed blocks); pairs with the fact xfs:inode.nblocks", "number", "512-byte units", "reader"),
    "xfs:blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "xfs:rdev": ("Entry: statx rdev major and minor, for a device node; null otherwise; pairs with the fact xfs:inode.rdev", "number", "[major, minor]", "reader"),
    "xfs:generation": ("Entry: FS_IOC_GETVERSION (di_gen); file and dir only; pairs with the fact xfs:inode.generation", "number", "u32", "reader"),
    "xfs:xflags": ("Entry: FS_IOC_FSGETXATTR fsx_xflags; file and dir only; pairs with the facts xfs:inode.flag.* and xfs:inode.flag2.*", "named", "list of FS_XFLAG_* names, lowercase", "reader"),
    "xfs:projid": ("Entry: FS_IOC_FSGETXATTR fsx_projid; file and dir only; pairs with the fact xfs:inode.projid", "number", "u32", "reader"),
    "xfs:fsx_extsize": ("Entry: FS_IOC_FSGETXATTR fsx_extsize; file and dir only; pairs with the fact xfs:inode.extsize", "number", "bytes", "reader"),
    "xfs:fsx_nextents": ("Entry: FS_IOC_FSGETXATTR fsx_nextents, the data fork's extents in core (a local fork counts as size/16); file and dir only; pairs with the fact xfs:inode.nextents", "number", "count", "reader"),
    "xfs:fsx_cowextsize": ("Entry: FS_IOC_FSGETXATTR fsx_cowextsize; file and dir only; pairs with the fact xfs:inode.cowextsize", "number", "bytes", "reader"),
    "xfs:fiemap": ("Entry: FS_IOC_FIEMAP of the data; file only, a directory has no such call; a realtime file's physical offsets are on the realtime device; pairs with the fact xfs:data.extents (touching extents joined)", "object", "list of {logical, physical, length} in bytes with flags (FIEMAP_EXTENT_* names, lowercase)", "reader"),
    "xfs:fiemap_xattr": ("Entry: FS_IOC_FIEMAP with FIEMAP_FLAG_XATTR (the attribute fork); file only", "object", "as xfs:fiemap", "reader"),
    "xfs:bulkstat": ("Entry: XFS_IOC_BULKSTAT of the inode, any type: extents (bs_extents64), aextents, forkoff, the bytes of the fork offset, extsize_blks, cowextsize_blks; pairs with the facts xfs:inode.nextents, anextents and forkoff (8-byte units)", "object", "{extents, aextents, forkoff, extsize_blks, cowextsize_blks}", "reader"),
    "xfs:statfs_bsize": ("Volume: statfs f_bsize; pairs with the fact xfs:sb.blocksize", "number", "bytes", "reader"),
    "xfs:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "xfs:statfs_blocks": ("Volume: statfs f_blocks: sb_dblocks less an internal log; sb_rblocks when the root directory has rtinherit", "number", "blocks", "reader"),
    "xfs:statfs_bfree": ("Volume: statfs f_bfree", "number", "blocks", "reader"),
    "xfs:statfs_bavail": ("Volume: statfs f_bavail", "number", "blocks", "reader"),
    "xfs:statfs_files": ("Volume: statfs f_files", "number", "inodes", "reader"),
    "xfs:statfs_ffree": ("Volume: statfs f_ffree", "number", "inodes", "reader"),
    "xfs:statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "xfs:statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "xfs:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount", "named", "list of option words as the driver prints them", "reader"),
    "xfs:geometry": ("Volume: XFS_IOC_FSGEOMETRY; pairs with the facts xfs:sb.* (blocksize, agblocks, agcount, logblocks, sectsize, inodesize, imax_pct, dblocks, rblocks, rextents, logstart)", "object", "struct xfs_fsop_geom by field name without version, uuid, sick and checked; sizes as the driver gives them; flags: list of XFS_FSOP_GEOM_FLAGS_* names, lowercase, of which `attr` and `quota` say only what is in use", "reader"),
    "xfs:log_recovery": ("Volume: the kernel log lines of the log recovery this mount did; null when it did none (norecovery)", "object", "list of the lines, without time and device", "reader"),
    "xfs:counts": ("Volume: XFS_IOC_FSCOUNTS: freedata, freertx, freeino, allocino (the in-core counters)", "object", "{freedata, freertx, freeino, allocino}", "reader"),
    "xfs:ag_geometry": ("Volume: XFS_IOC_AG_GEOMETRY of each AG; pairs with the fact xfs:ag.headers (length, icount, ifreecount)", "object", "list of {length, freeblks, icount, ifree}, by AG", "reader"),
    "xfs:rtgroup_geometry": ("Volume: XFS_IOC_RTGROUP_GEOMETRY of each realtime group; null without groups", "object", "list of {length, writepointer}, by group", "reader"),
}


def merged(extents):
    """[(logical, physical, length, unwritten)] with touching extents of one state joined: the driver's mapping calls join them
    (libxfs/xfs_bmap.c xfs_bmapi_update_map) and split where a range begins to be shared (xfs_reflink_trim_around_shared)."""
    out = []
    for lo, ph, n, un in extents:
        if out and out[-1][3] == un and out[-1][0] + out[-1][2] == lo and out[-1][1] + out[-1][2] == ph:
            out[-1] = (out[-1][0], out[-1][1], out[-1][2] + n, un)
        else:
            out.append((lo, ph, n, un))
    return out


XFLAG_BITS = {"realtime": "realtime", "prealloc": "prealloc", "immutable": "immutable", "append": "append", "sync": "sync",
              "noatime": "noatime", "nodump": "nodump", "rtinherit": "rtinherit", "projinherit": "projinherit",
              "nosymlinks": "nosymlinks", "extsize": "extsize", "extszinherit": "extszinherit", "nodefrag": "nodefrag",
              "filestream": "filestream"}   # di_flags: fsx_xflags (xfs_inode.c xfs_ip2xflags)


def unlisted(lines, objects):
    """The disagreements for inodes in use that the view does not list, without those no directory names: the file system's own
    (xfs:inode.internal) and the unlinked ones (link count 0)."""
    seen = {x.get("object") for x in lines}
    return [{"path": f.get("path") or f"<{n}>", "fact": "inode", "view": "not listed", "dump": "in use"} for n, f in sorted(objects.items())
            if n not in seen and not f.get("xfs:inode.internal") and f.get("xfs:inode.nlink") != 0]


def compare(lines, objects, vol):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `objects`: {inode number: its
    facts}; `vol`: the view's volume record and the volume facts in one dict."""
    dis = []

    def differ(path, fact, view, disk):
        if view != disk:
            dis.append({"path": path, "fact": fact, "view": view, "dump": disk})

    sb = lambda k: vol.get("xfs:sb." + k)  # noqa: E731
    if vol.get("state") == "refused":
        return dis
    bs, geo = sb("blocksize"), vol.get("xfs:geometry") or {}
    differ("/", "label", vol.get("label"), sb("fname") or None)
    differ("/", "uuid", vol.get("uuid"), sb("uuid"))
    for g, s in GEOM_SB.items():
        differ("/", g, geo.get(g), sb(s))
    # statfs leaves out an internal log (xfs_super.c xfs_statfs_data); of a directory whose files go to the realtime device it gives
    # that device (xfs_statfs_rt), less a reserve that only a read-write mount sets aside (xfs_mountfs): the view's is read-only
    realtime = sb("rblocks") and (objects.get(sb("rootino")) or {}).get("xfs:inode.flag.rtinherit")
    differ("/", "data_blocks", vol.get("xfs:statfs_blocks"), sb("rblocks") if realtime else
           sb("dblocks") - (sb("logblocks") if sb("logstart") else 0))
    heads = vol.get("xfs:ag.headers") or []
    for ag, (a, b) in enumerate(zip(vol.get("xfs:ag_geometry") or [], heads)):
        differ("/", f"ag{ag}", [a["length"], a["icount"], a["ifree"]], [b["length"], b["icount"], b["ifreecount"]])
    differ("/", "ags", len(vol.get("xfs:ag_geometry") or []), len(heads))
    for line in lines:
        p, f = line["path"], objects.get(line.get("object"))
        if f is None:
            dis.append({"path": p, "fact": "inode", "view": "present", "dump": "not among the inodes in use"})
            continue
        g = lambda k: f.get("xfs:inode." + k)  # noqa: E731
        if line.get("mode_octal") is None:   # the driver refused the inode: the line's errors say so
            continue
        differ(p, "type", line["type"], g("type"))
        differ(p, "permissions", int(line["mode_octal"], 8) & 0o7777, g("mode") & 0o7777)
        differ(p, "owner", [line["owner"]["uid"], line["owner"]["gid"]], [g("uid"), g("gid")])
        differ(p, "size", line["size"], g("size"))
        differ(p, "nlink", line["nlink"], g("nlink"))
        differ(p, "blocks", line["xfs:blocks"], g("nblocks") * (bs // 512))
        for view_key, t in (("mtime", "mtime"), ("atime", "atime"), ("ctime", "ctime"), ("btime", "crtime")):
            if g(t) is not None:
                differ(p, view_key, line[view_key], g(t))
        # a POSIX ACL is handed out in the posix_acl_xattr form, not the on-disk one: names only; a value the driver refused too
        acl = ("system.posix_acl_access", "system.posix_acl_default", "trusted.SGI_ACL_FILE", "trusted.SGI_ACL_DEFAULT")
        # xfs_xattr_put_listent lists such an attribute a second time under its raw name; a name_raw is compared by its bytes
        shown = {tally_xfs.text(bytes.fromhex(v["name_raw"])) if v and v.get("name_raw") else k: v for k, v in (line["xattrs"] or {}).items()}
        shown = {k: v for k, v in shown.items() if not (k in acl[2:] and acl[acl.index(k) - 2] in shown)}
        differ(p, "xattrs", {k: (None if k in acl or v is None else v["bytes"]) for k, v in shown.items()},
               {k: (None if k in acl or (k in shown and shown[k] is None) else n) for k, n in (f.get("xfs:xattr.names") or {}).items()})
        if line["type"] == "symlink":
            raw = line.get("target_raw")   # the tally writes the bytes that are not UTF-8 as \xNN
            differ(p, "target", bytes.fromhex(raw).decode("utf-8", "backslashreplace") if raw else line["target"], f.get("xfs:symlink.target"))
        if line["xfs:rdev"] is not None:
            differ(p, "rdev", "%d:%d" % tuple(line["xfs:rdev"]), g("rdev"))
        bstat = line["xfs:bulkstat"]
        if bstat is not None:
            differ(p, "bulkstat", [bstat["extents"], bstat["aextents"], bstat["forkoff"]],
                   [g("nextents"), g("anextents"), (g("forkoff") or 0) * 8])
        if line["xfs:generation"] is not None:
            differ(p, "generation", line["xfs:generation"], g("generation"))
        if line["xfs:xflags"] is not None:
            differ(p, "projid", line["xfs:projid"], g("projid") or 0)
            # xfs_fill_fsxattr counts a loaded local fork as if it held 16-byte extent records
            differ(p, "nextents", line["xfs:fsx_nextents"], g("size") // 16 if g("format") == "local" else g("nextents"))
            want = {v for k, v in XFLAG_BITS.items() if g("flag." + k)} | {k for k in ("dax", "cowextsize") if g("flag2." + k)}
            if sb("versionnum_bit.borg"):   # FS_XFLAG_CASEFOLD, set on every inode of a case-insensitive volume (xfs_ip2xflags)
                want.add("unknown_0x40000")
            differ(p, "xflags", sorted(set(line["xfs:xflags"]) - {"hasattr"}), sorted(want))
        ext = f.get("xfs:data.extents")
        if line["xfs:fiemap"] is not None and ext is not None and not any("data_inline" in e["flags"] for e in line["xfs:fiemap"]):
            rt = bool(g("flag.realtime"))   # the record's block number is one of the realtime section: only its place in the file
            agb, abits = sb("agblocks"), sb("agblklog")
            linear = lambda b: ((b >> abits) * agb + (b & ((1 << abits) - 1))) * bs  # noqa: E731
            seen = [(e["logical"], 0 if rt else e["physical"], e["length"], "unwritten" in e["flags"]) for e in line["xfs:fiemap"]]
            disk = [(o * bs, 0 if rt else linear(b), n * bs, bool(u)) for o, b, n, u in ext]
            if rt:
                seen, disk = [x[:1] + x[2:] for x in seen], [x[:1] + x[2:] for x in disk]
                span = lambda xs: sorted({(lo, un) for lo, n, un in xs})  # noqa: E731
                differ(p, "extent_starts", [x[0] for x in span(seen)][:1], [x[0] for x in span(disk)][:1])
                differ(p, "extent_bytes", sum(n for _, n, _ in seen), sum(n for _, n, _ in disk))
            else:
                differ(p, "extents", merged(seen), merged(disk))
    return dis + unlisted(lines, objects)


DUMP_LIMIT = 300        # seconds for one run of xfs_db or xfs_logprint: some 5 of a large volume, no end on a damaged tree
DUMP_OUTPUT = 1 << 30   # bytes of a run that writes without end


def tool_run(argv, cwd, env):
    """(exit code, what it wrote to stderr and then to stdout, None or how it was ended) of a dump tool: xfs_db crashes on some damaged volumes, or
    follows a loop. What a stopped run wrote is cut to its start, the same on each run."""
    import resource
    import tempfile
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
        p = subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                             preexec_fn=lambda: resource.setrlimit(resource.RLIMIT_FSIZE, (DUMP_OUTPUT, DUMP_OUTPUT)))
        ended = None
        try:
            p.wait(DUMP_LIMIT)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait()
            ended = f"no end within {DUMP_LIMIT} s"
        if ended is None and p.returncode < 0:
            ended = f"ended by signal {-p.returncode}"
        texts = []
        for f in (err, out):
            size = f.seek(0, 2)
            f.seek(0)
            texts.append(f.read(20000 if ended and size > 1 << 20 or ended and ended[0] == "n" else -1).decode("utf-8", "replace"))
    return p.returncode, "".join(texts).replace("\r\n", "\n"), ended


class Xfs(formats.Format):
    PACKAGES = ("xfsprogs",)
    START_SIZE = 300 << 20   # mkfs.xfs refuses less (mkfs/xfs_mkfs.c validate_supported) unless --unsupported
    FORMAT_ENV = {"SOURCE_DATE_EPOCH": str(FORMAT_TIME), "DETERMINISTIC_SEED": "1"}
    PLAIN_FLAGS = {"mkfs.xfs": ("-q", "-f")}
    STEP_TOOLS = ("xfs_io", "xfs_quota", "xfs_growfs", "xfs_freeze", "xfs_spaceman", "xfs_rtcp")
    HOST_TOOLS = ("xfs_db", "xfs_admin", "xfs_repair", "xfs_copy", "xfs_metadump", "xfs_mdrestore")
    IDLE_LINES = re.compile(r"^(No modify flag|Cannot get host|Repair may fail|the image and the host|Phase \d|\s+- |\s*$)")   # xfs_repair's frame, so that a row shows the finding
    KERNEL_PROBLEMS = rf"XFS(?: \([^)]*\))?: (?!{QUIET})"
    REPLAY_LINES = r"XFS(?: \([^)]*\))?: Starting recovery"
    CANNOT_RUN = (r"Deprecated (V4 format|ASCII case-insensitivity feature) \(\S+\) not supported by kernel|quota support not available"
                  r"|Only pagesize \(\d+\) or less is supported")
    CONTENT_STREAM = 2
    CASE_FOLDERS = False   # many cases are a state of the volume, its headers or its log
    ENTRY_VALUES = ("statx", "generation", "fsxattr")   # FIEMAP of files only (entry_values): xfs_dir_inode_operations has none
    REGISTRY = REGISTRY
    # xfs_repair counts these again, or sets them by what is in use (attr, quota); the sizes and the other feature flags are the volume's
    VOLUME_RECOUNTED = ("xfs:statfs_files", "xfs:counts", "xfs:ag_geometry", "xfs:rtgroup_geometry", "xfs:log_recovery", "xfs:geometry.flags:attr", "xfs:geometry.flags:quota")

    def plain_volumes(self):
        kinds = ([], ["-m", "metadir=0"], ["-m", "crc=0"], ["-b", "size=1024"], ["-b", "size=65536"], ["-m", "crc=0", "-b", "size=512"],
                 ["-s", "size=4096"], ["-i", "size=1024"], ["-n", "size=16384"])
        return [(["mkfs.xfs", "-q", "-f", *k, "$IMG"], (1 << 30) if "size=65536" in k else self.START_SIZE) for k in kinds]

    # ---- format and steps
    def format_argv(self, tool, args):
        return super().format_argv(tool, ["-q", "-f", *args])

    def host_argv(self, el, argv, step, img):
        """`$EDIT COMMAND ...`: scripts/xfs_edit.py on the image (`$IMG`), or with `--log $IMG<N>` / `--rt $IMG<N>` on another disk.
        `$BREAK EDITS`: the edits of a break file, by scripts/break-edit.py."""
        script = {"$EDIT": "xfs_edit.py", "$BREAK": "break-edit.py"}.get(argv[0])
        if not script:
            return None
        return ["python3", str(HERE / script), *argv[1:]] + ([] if str(img) in argv else [str(img)])

    def check_host_tool(self, el, tool, argv, step, img, loop, first):
        if tool == "xfs_repair" and "-n" in argv:
            raise el.Fatal("host step xfs_repair -n: a build step changes the image; observe runs the checker")
        return super().check_host_tool(el, tool, argv, step, img, loop, first)

    def content_steps(self, argv):
        import contents
        path, name = contents.view_path, Path(argv[0]).name
        if name in ("$OPS", "ops.py"):
            if argv[1] == "whiteout":
                return [("move", path(argv[2]), path(argv[3]))]
            o = dict(zip(argv[3::2], argv[4::2]))
            if argv[1] == "write-direct":
                import content
                return [("write", path(argv[2]), content.parse_ranges(o["--ranges"]),
                         {"stream": int(o.get("--stream", 1)), "seed": o["--seed"], "identity": o["--identity"]})]
            if argv[1] == "attr-set":   # --between FILE: a block of zeros at its end for each attribute
                return [("grow", path(o["--between"]), 4096 * int(o["--count"]))] if "--between" in o else []
            return [("grow", path(argv[2]), 2 * int(o.get("--block", 4096)) * int(o["--count"]))] if argv[1] == "punch-half" and "--at" not in o else []
        return io_steps(argv, path) if name == "xfs_io" else []

    # ---- the driver
    def given(self, mount):
        """The options without those that name a disk that is not there (`missing`): the driver's own complaint is wanted, not one about the option."""
        gone = {f"/dev/vd{chr(ord('a') + n)}" for n in self.missing}
        return [o for o in mount if o.split("=")[-1] not in gone]

    def reader_options(self, mount):
        return super().reader_options(self.given(mount))

    def view_options(self, mount):
        """As the volume lies: read-only and no log recovery, the other disks still named, no quota option (it needs a write)."""
        return ["ro", "norecovery"] + [o for o in self.given(mount) if o.split("=")[0] in ("logdev", "rtdev", "nouuid")]

    def replayed_options(self, facts, mount):
        """A normal read-only mount, which replays the log, when the log as it lies (the tally's xfs:log.state) is not clean or zeroed; and
        when a structure's LSN is ahead of the log, which the driver finds only when it has read the log."""
        if not replays(facts) and not facts.get("xfs:lsn.ahead"):
            return None
        return [o for o in self.view_options(mount) if o != "norecovery"]

    def entry_values(self, vm, path, kind, fd, guard):
        """XFS_IOC_BULKSTAT of the inode, through the mount point: also for what cannot be opened (symlinks, device nodes)."""
        import fcntl

        def one():
            ino = os.lstat(path).st_ino
            req = bytearray(struct.pack("<QIIII40x", ino, 0x4, 1, 0, 0) + bytes(192))   # XFS_BULK_IREQ_NREXT64
            top = os.open(vm.MNT, os.O_RDONLY)
            try:
                fcntl.ioctl(top, IOC_BULKSTAT, req)
            finally:
                os.close(top)
            b = struct.unpack_from(BULKSTAT_FMT, req, 64)
            if struct.unpack_from("<I", req, 16)[0] != 1 or b[0] != ino:   # the next inode in use: this one is not
                return None
            return {"extents": b[29], "aextents": b[22], "forkoff": b[24], "extsize_blks": b[19], "cowextsize_blks": b[18]}
        maps = kind == "file" and fd is not None
        return {"xfs:bulkstat": guard("XFS_IOC_BULKSTAT", one),
                "xfs:fiemap": guard("FS_IOC_FIEMAP", lambda: vm.fiemap(fd)) if maps else None,
                "xfs:fiemap_xattr": guard("FS_IOC_FIEMAP:xattr", lambda: vm.fiemap(fd, xattr=True)) if maps else None}

    def view(self, vm, seed):
        """What the driver said of the log is read before the walk: a damaged table of a big folder fills the kernel's log and pushes it out."""
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            options = next(x.rpartition(" ")[2].strip().split(",") for x in f if x.split()[4] == vm.MNT)
        self.recovered = recovery(vm.kernel_log(), options)
        return super().view(vm, seed)

    def volume_values(self, vm):
        import fcntl
        fd = os.open(vm.MNT, os.O_RDONLY)
        try:
            geo = dict(zip(GEOM, struct.unpack(GEOM_FMT, fcntl.ioctl(fd, IOC_FSGEOMETRY, bytes(256)))))
            counts = struct.unpack("<4Q", fcntl.ioctl(fd, IOC_FSCOUNTS, bytes(32)))
            ags, groups = [], []
            for ag in range(geo["agcount"]):
                a = struct.unpack_from("<8I", fcntl.ioctl(fd, IOC_AG_GEOMETRY, struct.pack("<I124x", ag)))
                ags.append({"length": a[1], "freeblks": a[2], "icount": a[3], "ifree": a[4]})
            for g in range(geo["rgcount"]):
                r = struct.unpack_from("<6I", fcntl.ioctl(fd, IOC_RTGROUP_GEOMETRY, struct.pack("<I124x", g)))
                groups.append({"length": r[1], "writepointer": r[5]})
        finally:
            os.close(fd)
        geo["flags"] = xd.bit_names(geo["flags"], GEOM_FLAGS)
        return {"xfs:geometry": {k: v for k, v in geo.items() if k not in ("uuid", "version", "sick", "checked")},
                "xfs:counts": dict(zip(("freedata", "freertx", "freeino", "allocino"), counts)), "xfs:ag_geometry": ags,
                "xfs:rtgroup_geometry": groups or None, "xfs:log_recovery": self.recovered}

    # ---- dump, oracle, checker
    def dump(self, el, img, others, numbers, cmdfile):
        """The raw dump text: xfs_db of the superblocks, the AG headers, the realtime superblock, the metadata directory and each
        inode of the view, then xfs_logprint's transactions of the log (cut out of the image: with a file it takes the whole file
        for the log, logprint/logprint.c logstat)."""
        env, cwd, disks = el.tool_env(), img.parent, dict((role, p) for p, role in others)
        self.realtime_disk = next((n for n, (_, role) in enumerate(others, 1) if role == "realtime"), 0)   # for unread_blocks, later in the same observation
        flags = [x for role, flag in (("log", "-l"), ("realtime", "-R")) if role in disks for x in (flag, disks[role].name)]
        db = lambda *c: [el.tool("xfs_db"), "-r", *flags, *c, img.name]  # noqa: E731
        parts = []

        def run(argv, shown):
            code, body, ended = tool_run(argv, cwd, env)
            if code and not ended and not body.strip():
                raise el.Fatal(f"{shown} exit {code}")
            parts.append(f"$ {shown}\n{body}" + ("" if body.endswith("\n") else "\n") + (f"# {ended}\n" if ended else f"# exit {code}\n" if code else ""))

        with open(img, "rb") as f:
            sb = xd.fields(xd.SB, f.read(xd.SIZES["sb"]))
        sane = sb["magicnum"] == 0x58465342 and 0 < sb["agcount"] <= 4096
        cmds = []
        for ag in range(sb["agcount"] if sane else 1):
            for what in ("sb", "agf", "agi", "agfl"):
                cmds += [f"echo {what} {ag}", f"{what} {ag}", "print"]
        if ("realtime" in disks or sb["rblocks"]) and not sb["features_incompat"] & 0x200:   # a zoned volume has no realtime superblock
            cmds += ["echo rtsb", "rtsb", "print"]
        if sb["features_incompat"] & 0x100 and sb["versionnum"] & 0xF == 5:
            cmds += ["echo ls -m /", "ls -m /", "ls -m /rtgroups", "ls -m /quota"]
        for n in sorted(set(numbers)):
            cmds += [f"echo inode {n}", f"inode {n}", "print"]
        Path(cmdfile).write_text("\n".join(cmds) + "\n", encoding="utf-8")
        run(db("-c", f"source {Path(cmdfile).name}"), " ".join(["xfs_db", "-r", *flags, "-c", f"'source {Path(cmdfile).name}'", img.name]))
        log = disks.get("log")
        if log is None and sane and sb["logstart"]:
            log, size = img.with_name(img.stem + ".log"), sb["logblocks"] * sb["blocksize"]
            at = ((sb["logstart"] >> sb["agblklog"]) * sb["agblocks"] + (sb["logstart"] & (1 << sb["agblklog"]) - 1)) * sb["blocksize"]
            with open(img, "rb") as src, open(log, "wb") as dst:
                src.seek(at)
                for off in range(0, size, 1 << 20):
                    piece = src.read(min(1 << 20, size - off))
                    dst.seek(off)
                    if piece.strip(b"\0"):
                        dst.write(piece)
                dst.truncate(size)
            parts.append(f"# {log.name}: the {size} bytes of {img.name} at {at}, the log\n")
        if log is not None:
            run([el.tool("xfs_logprint"), "-f", "-t", "-b", "-i", "-q", log.name], f"xfs_logprint -f -t -b -i -q {log.name}")
            parts[-1] = re.sub(r"\b([aq]):0x[0-9a-f]+", r"\1:(memory)", parts[-1])   # the tool's own pointers, other ones on each run
        return "".join(parts)

    def unread_blocks(self, line, facts):
        """FIEMAP's places of a realtime file are on the realtime device, where that is a disk of its own."""
        disk = self.realtime_disk if "realtime" in (line.get("xfs:xflags") or []) else 0
        return [(disk, at, n) for _, at, n in super().unread_blocks(line, facts)]

    def oracle(self, lines, facts, volume):
        objects = {f["xfs:inode.number"]: f for f in facts["objects"] if "xfs:inode.number" in f}
        return compare(lines, objects, dict(volume, **facts["volume"]))

    def check(self, el, img, others, volume):
        """rules.md section 3: `xfs_repair -n`; when it does not say clean `xfs_repair -e` and `-n` again. `-L` is never used: a dirty
        log and version 1 inodes are refusals (nothing changed), which say nothing about the volume: mounted_check does."""
        runs = []

        def repair(mode, img=img, others=others, note=""):
            flags = [(DEVICE_OPTIONS[role][1], p) for p, role in others if role in DEVICE_OPTIONS]
            real, shown = [str(x) for f in flags for x in f], [x for o, p in flags for x in (o, note + p.name)]
            r = el.run_tool([el.tool("xfs_repair"), mode, "-f", *real, img], shown=["xfs_repair", mode, "-f", *shown, note + img.name])
            r["output"] = [re.sub(r"( detected at )0x[0-9a-f]+", r"\1(memory)", x) for x in r["output"]]   # its own code's place, another on each run
            runs.append(r)
            if not r.get("ended") and r["exit"] not in (0, 1, 2, 4):   # a usage error: no verdict of rules.md
                raise el.Fatal(f"xfs_repair {mode}: exit {r['exit']}: {' / '.join(r['output'][-3:])}")
            return r["exit"], r

        first, _ = repair("-n")
        if replays(volume):   # before any repair, and whatever the first run says
            self.mounted_check(el, img, others, repair, runs, "replayed")
        elif any(V1_REFUSAL in x for x in runs[0]["output"]):
            self.mounted_check(el, img, others, repair, runs, "mounted")
        if any(r.get("ended") for r in runs):   # xfs_repair crashed or was stopped at the time limit
            return {"runs": runs, "state": "abort", "repaired": False}
        if first == 0:
            return {"runs": runs, "state": "clean", "repaired": False}
        done, _ = repair("-e")
        if done not in (0, 4):
            return {"runs": runs, "state": "abort", "repaired": False}
        last, again = repair("-n")
        if again.get("ended"):
            return {"runs": runs, "state": "abort", "repaired": True}
        return {"runs": runs, "state": "fixed" if last == 0 else "report-only", "repaired": True}

    def case_state(self, case, checked):
        """None (unchecked) for a volume of version 1 inodes: xfs_repair does not support it and looked at nothing."""
        return None if any(V1_REFUSAL in x for r in checked["runs"] for x in r["output"]) else checked["state"]

    def mounted_check(self, el, img, others, repair, runs, where):
        """`xfs_repair -n` of a further copy that a normal read-write mount changed first, because xfs_repair refuses the volume as it
        lies and so says nothing about damage: `replayed`: the mount replayed the dirty log; `mounted`: it took a volume of version 1
        inodes over into the version 2 form. The mount and the check go into `runs` as runs on `<where>/<file>`; the verdict stays the
        refusal. el.Fatal when the copy is damaged then, or the driver refuses it, unless the design's `damage_after_replay` names every
        line that says so, and no line that is not there."""
        folder = img.parent / where
        shutil.rmtree(folder, ignore_errors=True)
        folder.mkdir()
        for p in [img] + [p for p, _ in others]:
            subprocess.run(["cp", "--sparse=always", str(p), str(folder / p.name)], check=True)
        copy, options = folder / img.name, ["rw"] + [f"{DEVICE_OPTIONS[role][0]}=/dev/vd{chr(ord('b') + n)}"
                                                     for n, (_, role) in enumerate(others) if role in DEVICE_OPTIONS]
        res = el.vm_job(copy, ["read", "--opts", ",".join(options)], work=img.parent.parent, label=f"vm-{where}")   # mount, unmount
        refused = res["volume_word"] == "refuses"
        runs.append({"argv": ["mount", "-t", "xfs", "-o", ",".join(options), f"{where}/{img.name}"], "exit": 32 if refused else 0,
                     "output": [x for x in res["dmesg"] if re.search(r"XFS(?: \([^)]*\))?: ", x)]})
        if not refused:
            if where == "replayed":
                recovery(res["dmesg"], options, dirty=True)
            code, _ = repair("-n", copy, [(folder / p.name, role) for p, role in others], f"{where}/")
        shutil.rmtree(folder)
        bad = refused or code != 0
        found = [x for x in el.kernel_problems(res["dmesg"])] or runs[-1]["output"] if refused else [x for x in runs[-1]["output"] if not re.match(REPAIR_QUIET, x)] if bad else []
        slug = re.sub(r"(-img0)?\.[a-z0-9]+$", "", img.name)
        design = el.CATALOG / "designs" / f"{slug}.json"
        said = (json.loads(design.read_text(encoding="utf-8")) if design.is_file() else {}).get("damage_after_replay")
        if said is None and not bad:
            return
        if said is not None and not (isinstance(said, dict) and set(said) == {"refused", "lines", "reason"} and said["lines"] and said["reason"]):
            raise el.Fatal('the design\'s "damage_after_replay" is {"refused": true|false, "lines": [a part of each line], "reason"}')
        said = said or {"refused": refused, "lines": []}
        odd = [x for x in found if not any(t in x for t in said["lines"])]
        gone = [t for t in said["lines"] if not any(t in x for x in found)]
        if odd or gone or said["refused"] != refused or bad and not found:
            what = "the driver refuses a read-write mount" if refused else f"xfs_repair -n after a read-write mount exits {code}"
            raise el.Fatal(f"{what} ({where}); not named in the design's `damage_after_replay`: {odd or 'nothing'}; named and not found: {gone or 'nothing'}")


FORMAT = Xfs()
