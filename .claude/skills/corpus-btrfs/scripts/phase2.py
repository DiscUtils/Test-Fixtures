"""Btrfs's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): btrfs-progs and the kernel driver, volumes of several devices,
the view (the whole tree from the top level subvolume; without log replay, or, of a volume with a log, what a normal mount gives), the field editor as a host step, the dump, the
second oracle over the tally's facts, and the verdicts of `btrfs check` (catalog/btrfs/rules.md section 3). The host's part and the build VM's; imported, not run.
`linux:` sources are v7.3."""
import errno
import os
import re
import struct
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
EDITOR = HERE / "btrfsedit.py"
SUPER, NUM_DEVICES = 65536, 136                                # btrfs_super_block.num_devices
INO_LOOKUP, FS_INFO, GET_FEATURES = 0xD0009412, 0x8400941F, 0x80189439   # linux:include/uapi/linux/btrfs.h
CSUMS = {0: "crc32c", 1: "xxhash64", 2: "sha256", 3: "blake2b"}

REGISTRY = {
    "btrfs:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask)", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "btrfs:blocks": ("Entry: statx stx_blocks (inode.c btrfs_getattr: nbytes rounded up to sectors); pairs with the fact btrfs:inode.nbytes", "number", "512-byte units", "reader"),
    "btrfs:blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "btrfs:rdev": ("Entry: statx rdev major and minor, for a device node; null otherwise; pairs with the facts btrfs:inode.major and minor", "number", "[major, minor]", "reader"),
    "btrfs:flags": ("Entry: FS_IOC_GETFLAGS (ioctl.c btrfs_inode_flags_to_fsflags); file and dir only; pairs with the fact btrfs:inode.flags", "named", "list of FS_*_FL names without prefix and suffix, lowercase; unknown_0x<bit>", "reader"),
    "btrfs:generation": ("Entry: FS_IOC_GETVERSION (the inode's generation); file and dir only", "number", "u32", "reader"),
    "btrfs:xflags": ("Entry: FS_IOC_FSGETXATTR fsx_xflags; file and dir only", "named", "list of FS_XFLAG_* names, lowercase", "reader"),
    "btrfs:projid": ("Entry: FS_IOC_FSGETXATTR fsx_projid, always 0", "number", "u32", "reader"),
    "btrfs:fsx_extsize": ("Entry: FS_IOC_FSGETXATTR fsx_extsize, always 0", "number", "bytes", "reader"),
    "btrfs:fsx_nextents": ("Entry: FS_IOC_FSGETXATTR fsx_nextents, always 0", "number", "count", "reader"),
    "btrfs:fsx_cowextsize": ("Entry: FS_IOC_FSGETXATTR fsx_cowextsize, always 0", "number", "bytes", "reader"),
    "btrfs:fiemap": ("Entry: FS_IOC_FIEMAP of the data; file only. `physical` is a logical address of the volume, not a byte of a device; the driver joins neighbours; pairs with the facts btrfs:ext.*", "object", "list of {logical, physical, length} in bytes with flags (FIEMAP_EXTENT_* names, lowercase)", "reader"),
    "btrfs:tree": ("Entry: ioctl BTRFS_IOC_INO_LOOKUP: the subvolume that the object lies in; file and dir only; pairs with the fact btrfs:inode.tree", "number", "tree id", "reader"),
    "btrfs:label_error": ("Volume: the error that ioctl FS_IOC_GETFSLABEL ends with, only when it does", "named", "errno name", "reader"),
    "btrfs:statfs_bsize": ("Volume: statfs f_bsize; pairs with the fact btrfs:super.sectorsize", "number", "bytes", "reader"),
    "btrfs:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "btrfs:statfs_blocks": ("Volume: statfs f_blocks (super.c btrfs_statfs: total_bytes of the super block over the copies that data has)", "number", "blocks", "reader"),
    "btrfs:statfs_bfree": ("Volume: statfs f_bfree, estimated", "number", "blocks", "reader"),
    "btrfs:statfs_bavail": ("Volume: statfs f_bavail, estimated", "number", "blocks", "reader"),
    "btrfs:statfs_files": ("Volume: statfs f_files, always 0", "number", "count", "reader"),
    "btrfs:statfs_ffree": ("Volume: statfs f_ffree, always 0", "number", "count", "reader"),
    "btrfs:statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "btrfs:statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "btrfs:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c btrfs_show_options)", "named", "list of option words as the driver prints them", "reader"),
    "btrfs:fs_info": ("Volume: ioctl BTRFS_IOC_FS_INFO; pairs with the facts btrfs:super.* of these names", "object", "{max_id, num_devices, nodesize, sectorsize, csum_type, generation, metadata_uuid}", "reader"),
    "btrfs:features": ("Volume: ioctl BTRFS_IOC_GET_FEATURES: the feature words of the super block in memory; pairs with the facts btrfs:super.compat, compat_ro and incompat", "object", "{compat, compat_ro, incompat}, hex", "reader"),
}


def said(o, x):
    return o.get("btrfs:" + x)


def compare(lines, facts, view):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `view`: its volume record."""
    dis, vol = [], facts["volume"]
    if view.get("state") in ("refused", "hangs", "crashes"):
        return dis

    def differ(path, fact, a, b):
        if a != b:
            dis.append({"path": path, "fact": fact, "view": a, "dump": b})

    v = lambda k: said(vol, k)  # noqa: E731
    info = view.get("btrfs:fs_info") or {}
    extra = 1 if v("dev.replace_target") and v("dev.replace") in ("started", "suspended") else 0      # the driver counts the target of a replace that is not over
    if not v("dev.seeds"):                                     # of a volume on a seed the driver tells its own devices, the super block has the seed's too
        differ("/", "num_devices", info.get("num_devices"), v("super.num_devices") + extra)
    for k in ("nodesize", "sectorsize"):
        differ("/", k, info.get(k), v("super." + k))
    differ("/", "csum_type", info.get("csum_type"), CSUMS.get(v("super.csum_type")))
    differ("/", "generation", info.get("generation"), v("super.generation"))
    if not view.get("btrfs:label_error") and "label_raw" not in view:
        differ("/", "label", view.get("label") or "", v("super.label") or "")
    if v("logs.trees") and any("nologreplay" in x for x in view.get("btrfs:mount_options") or []):
        return dis                                             # the facts are of the volume after the replay, this view is of the one before; against-linux.py compares the replayed one
    by_path = {}
    for x in lines:                                            # a name that is not UTF-8: the view has its bytes beside it, the tally escapes in the path
        p = x["path"]
        if x.get("name_raw"):
            p = p[:p.rindex("/") + 1] + bytes.fromhex(x["name_raw"]).decode("utf-8", "backslashreplace")
        by_path.setdefault(p, []).append(x)
    unread = [p.rstrip("/") + "/" for p, xs in by_path.items() if any((x.get("errors") or {}).keys() & {"lstat", "readdir"} for x in xs)]
    seen = {"/"}
    for f in facts["objects"]:
        p, g = f["path"], lambda k, d=None, f=f: f.get("btrfs:" + k, d)  # noqa: E731
        if any(p.startswith(u) for u in unread):
            continue
        seen.add(p)
        if p not in by_path:
            dis.append({"path": p, "fact": "entry", "view": "not shown", "dump": "present"})
            continue
        for x in by_path[p]:
            if x.get("mode_octal") is None or g("stub.why"):   # lstat failed: the errors say it; a folder that the driver makes up has no inode
                continue
            differ(p, "type", x["type"], {"char": "chardev", "block": "blockdev"}.get(g("inode.type"), g("inode.type")))
            differ(p, "permissions", int(x["mode_octal"], 8) & 0o7777, int(str(g("inode.perm", 0)), 8))
            differ(p, "owner", [x["owner"]["uid"], x["owner"]["gid"]], [g("inode.uid", 0), g("inode.gid", 0)])
            differ(p, "size", x["size"], g("inode.size", 0))
            differ(p, "nlink", x["nlink"], g("inode.nlink", 0))
            differ(p, "blocks", x.get("btrfs:blocks"), -(-g("inode.nbytes", 0) // 4096) * 8 if v("super.sectorsize") == 4096 else x.get("btrfs:blocks"))
            if x.get("btrfs:tree") is not None:
                differ(p, "tree", x["btrfs:tree"], g("inode.tree"))
            if x.get("btrfs:rdev") is not None:
                differ(p, "rdev", list(x["btrfs:rdev"]), [g("inode.major", 0), g("inode.minor", 0)])
            if x["type"] == "symlink" and x.get("target") is not None:
                differ(p, "target_bytes", len(bytes.fromhex(x["target_raw"])) if x.get("target_raw") else len(x["target"].encode()), g("sym.bytes", 0))
            shown = [k for k in x.get("xattrs") or {} if not (k == "btrfs.compression")]
            differ(p, "xattrs", len(shown), g("xattr.count", 0) - ("btrfs.compression" in (g("xattr.names") or [])))
    for p in by_path:
        if p not in seen and not any(p.startswith(u) for u in unread):
            dis.append({"path": p, "fact": "entry", "view": "present", "dump": "no entry of this name"})
    return dis


def several(dev):
    """Whether the volume on `dev` has more devices than this one, or the VM has: they are scanned before the mount."""
    if os.path.exists("/dev/vdb"):
        return True
    try:
        with open(dev, "rb") as f:
            f.seek(SUPER + NUM_DEVICES)
            return struct.unpack("<Q", f.read(8))[0] > 1
    except (OSError, struct.error):
        return False


# the cases whose right reader reads everything, a bad copy of something or not
COPIES_SERVE = ("BTRFS-VAL-", "BTRFS-DMG-RAID-", "BTRFS-DMG-SUPER-001")
OTHER_COPY = re.compile(r"checksum verify failed on logical|csum failed root|parent transid verify failed")


class Btrfs(formats.Format):
    PACKAGES = ("btrfs-progs",)
    TOOL_ROWS = ("e2fsprogs",)                                 # mkfs.ext4, for the volumes that btrfs-convert makes
    PLAIN_FLAGS = {"mkfs.btrfs": ("-q",)}
    START_SIZE = 128 << 20
    CONTENT_STREAM = 2
    READER_OPTIONS = ("ro", "subvolid=5")                      # rules.md section 3
    CASE_FOLDERS = False                                       # many cases are a state of the volume, its devices or its log
    ENTRY_VALUES = ("statx", "flags", "generation", "fsxattr")   # FIEMAP of files only (entry_values): a folder has no such call
    STEP_TOOLS = ("btrfs", "btrfstune", "chgrp")
    HOST_TOOLS = ("btrfstune", "btrfs", "btrfs-convert")
    IN_VM = ("check",)                                         # `btrfs check` finds the other devices only among block devices
    # `BTRFS warning (device vda): ...`; the lines of level info say what a mount does
    KERNEL_PROBLEMS = r"BTRFS (?:warning|error|critical|alert|emergency|panic)|BTRFS: (?:error|Transaction aborted)"
    REPLAY_LINES = r"BTRFS info \(device [^)]*\): start tree-log replay"
    CANNOT_RUN = r"sectorsize (?:8192|16384|32768) not yet supported for page size"     # 65536 is a case of its own, which the arm64 kernel read (cases_old.py)
    VOLUME_RECOUNTED = ("btrfs:fs_info.generation",)
    REGISTRY = REGISTRY

    def tool_env(self, prefixes):
        return {"TZ": "UTC", "LC_ALL": "C.UTF-8"}

    # ---- steps
    def host_argv(self, el, argv, step, img):
        """`$BTRFSEDIT $IMG -- EDIT ...`: the field editor (scripts/btrfsedit.py) on the unmounted image and the volume's other devices."""
        if argv[0] != "$BTRFSEDIT":
            return None
        if len(argv) < 4 or argv[1] != str(img) or "--" not in argv:
            raise el.Fatal(f"host step $BTRFSEDIT: `$BTRFSEDIT $IMG -- EDIT ...`: {' '.join(argv)[:120]}")
        others = sorted(img.parent.glob(re.sub(r"-img0\.dd$", "-img[1-9]*.dd", img.name)), key=lambda p: (len(p.name), p.name)) if img.name.endswith("-img0.dd") else []
        return ["python3", str(EDITOR), str(img), *map(str, others), *argv[2:]]

    def content_steps(self, argv):
        """What ops.py's commands and `btrfs` do to the bytes of files."""
        import content
        from contents import view_path
        name = Path(argv[0]).name
        if name == "btrfs":
            a = [x for x in argv if x != "-r"]
            if a[1:3] == ["subvolume", "create"]:
                return [("folder", view_path(p)) for p in a[3:] if view_path(p)]
            if a[1:3] == ["subvolume", "delete"]:
                return [("remove", view_path(p)) for p in a[3:] if view_path(p)]
            return []
        if name not in ("$OPS", "ops.py"):
            return []
        a, val = list(argv[1:]), {}
        for o in ("--seed", "--root", "--stream"):
            if o in a:
                n = a.index(o)
                val[o] = a[n + 1]
                del a[n:n + 2]
        gen = lambda p: {"stream": int(val.get("--stream", 2)), "seed": val.get("--seed"), "identity": p}  # noqa: E731
        p = view_path(a[1]) if len(a) > 1 else None
        if a[0] == "append":
            return [("write", view_path(f), [(0, int(a[1]) * int(a[2]))], gen(view_path(f))) for f in a[3:]]
        if a[0] == "zeros":
            rs = content.parse_ranges(a[2])
            return [("grow", p, max(o + n for o, n in rs)), ("zero", p, rs)]
        if a[0] == "clone":
            return [("clone", p, view_path(a[2]), int(a[3]), int(a[4]), int(a[5]))]
        if a[0] == "encoded":
            return [("write", p, [(0, int(a[3]))], gen(p)), ("grow", p, int(a[2]))]
        return []

    # ---- the driver
    def view_options(self, mount):
        return ["ro", "rescue=nologreplay", "subvolid=5", *(["degraded"] if self.missing or "degraded" in mount else [])]

    def reader_options(self, mount):
        out = super().reader_options(mount)
        return out + ["degraded"] if self.missing and "degraded" not in out else out

    def replayed_options(self, facts, mount):
        """A normal read-only mount, which replays the log, when the super block names one."""
        return [o for o in self.view_options(mount) if o != "rescue=nologreplay"] if facts.get("btrfs:logs.trees") else None

    def open_commands(self, dev, mnt, mtype, options):
        """The kernel first forgets the disks of an earlier image: one of a rebuild has the same UUIDs."""
        return ([["btrfs", "device", "scan", "--forget"], ["btrfs", "device", "scan"]] if several(dev) else []) + super().open_commands(dev, mnt, mtype, options)

    def entry_values(self, vm, path, kind, fd, guard):
        out = {"btrfs:tree": None, "btrfs:fiemap": None}
        if fd is not None and kind in ("file", "dir"):
            out["btrfs:tree"] = guard("BTRFS_IOC_INO_LOOKUP", lambda: self.tree_of(fd))
            if kind == "file":
                out["btrfs:fiemap"] = guard("FS_IOC_FIEMAP", lambda: vm.fiemap(fd))
        return out

    @staticmethod
    def tree_of(fd):
        import fcntl
        b = bytearray(struct.pack("<QQ4080x", 0, 256))
        fcntl.ioctl(fd, INO_LOOKUP, b)
        return struct.unpack_from("<Q", b)[0]

    def volume_values(self, vm):
        import fcntl
        fd = os.open(vm.MNT, os.O_RDONLY)
        try:
            b = fcntl.ioctl(fd, FS_INFO, struct.pack("<QQ16sIIIHHQQ16s944x", 0, 0, b"", 0, 0, 0, 0, 0, 7, 0, b""))
            f = struct.unpack("<3Q", fcntl.ioctl(fd, GET_FEATURES, bytes(24)))
        finally:
            os.close(fd)
        x = struct.unpack("<QQ16sIIIHHQQ16s944x", b)
        return {"btrfs:fs_info": {"max_id": x[0], "num_devices": x[1], "nodesize": x[3], "sectorsize": x[4], "csum_type": CSUMS.get(x[6], str(x[6])), "generation": x[9], "metadata_uuid": x[10].hex()},
                "btrfs:features": dict(zip(("compat", "compat_ro", "incompat"), map(hex, f)))}

    def read_case(self, vm, case):
        """rules.md section 3: everything in the case's folder, or, for a case without one (a state of the volume, an entry of the root), the whole tree."""
        if any(os.path.lexists(p) for p in vm.case_dirs(case)):          # the folder carries the name of the day the disk was built
            word = vm.read_subject(case)
        else:
            word = "error-on-access" if vm.read_objects([vm.MNT]) else "reads-as-valid"
        if word == "reads-as-valid" and case.startswith(COPIES_SERVE) and any(OTHER_COPY.search(x) for x in vm.kernel_log()):
            return "uses-redundant-copy"                       # everything read, and a copy of something was bad (a broken form's records say warn-continue)
        return word

    def case_lines(self, lines, case, folder):
        """A case without a folder is the whole view."""
        return super().case_lines(lines, case, folder) or lines

    # ---- dump, oracle, checker
    def dump_commands(self, el, disks, numbers):
        return [["btrfs", "inspect-internal", "dump-super", "-a", "-f", d] for d in disks] + [["btrfs", "inspect-internal", "dump-tree", "--noscan", *disks]]

    def unread_blocks(self, line, facts):
        """FIEMAP names logical addresses; what lies under a preallocated extent is the fact ext.stale, which the case rules ask for."""
        return []

    def oracle(self, lines, facts, volume):
        return compare(lines, facts, volume)

    def check(self, el, img, others, volume):
        """`btrfs check` without a change; where that finds something, a repair and the first run again (rules.md section 3)."""
        first = ["btrfs", "check", "--readonly", "--check-data-csum", str(img)]
        closed = lambda r: any(re.match(r"found \d+ bytes used", x) for x in r["output"])  # noqa: E731
        runs = [el.run_tool(first)]
        if runs[0]["exit"] == 0 and not runs[0].get("ended"):
            return {"runs": runs, "state": "clean", "repaired": False}
        repair = ["btrfs", "check", "--repair", "--force", str(img)]   # it asks before it throws a log away
        runs += [el.run_tool(["/bin/sh", "-c", 'echo y | exec "$@"', "sh", el.tool("btrfs"), *repair[1:]], shown=repair), el.run_tool(first)]
        last = runs[-1]
        state = "abort" if any(r.get("ended") for r in runs) or not closed(last) and last["exit"] else "fixed" if last["exit"] == 0 else "report-only"
        opened = not any("cannot open file system" in x for x in runs[1]["output"])
        return {"runs": runs, "state": state, "repaired": opened}

    def plain_volumes(self):
        """The node and sector sizes, checksums and features that mkfs.btrfs writes on one device."""
        return [(["mkfs.btrfs", "-q", *o, "$IMG"], 128 << 20) for o in ([], ["-n", "4096"], ["-n", "65536"], ["--csum", "xxhash"], ["--csum", "sha256"], ["--csum", "blake2"],
                                                                        ["-O", "mixed-bg"], ["-O", "^no-holes"], ["-m", "single"], ["-d", "dup"])]


FORMAT = Btrfs()
