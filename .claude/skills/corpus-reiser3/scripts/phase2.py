"""ReiserFS's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): mkreiserfs and the kernel driver, a log on a second disk, the view (always
after the replay of the log: this driver has no mount without it), the field editor as a host step, the dump, the second oracle over the tally's facts, and the verdicts of
`reiserfsck --check` (catalog/reiser3/rules.md section 3). The host's part and the build VM's; imported, not run.

Two kernels read: 6.12, and for the 3.5 and upgraded volumes that Linux 5.11 and later refuse in part 5.10 (env-reiser3-5.10.tsv; build-disk.sh chooses by the design)."""
import errno
import importlib.util
import os
import re
import struct
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
EDITOR = HERE / "reiserfsedit.py"
SUPER = 65536

REGISTRY = {
    "reiser3:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask)", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "reiser3:blocks": ("Entry: statx stx_blocks; pairs with sd_blocks of the stat data", "number", "512-byte units", "reader"),
    "reiser3:blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "reiser3:rdev": ("Entry: statx rdev major and minor, for a device node; null otherwise; pairs with the facts reiser3:inode.major and minor", "number", "[major, minor]", "reader"),
    "reiser3:flags": ("Entry: FS_IOC_GETFLAGS, with the mount option attrs only; pairs with the fact reiser3:inode.attrs", "named", "list of FS_*_FL names without prefix and suffix, lowercase; unknown_0x<bit>", "reader"),
    "reiser3:generation": ("Entry: FS_IOC_GETVERSION; file and dir only; pairs with the fact reiser3:inode.word", "number", "u32", "reader"),
    "reiser3:label_error": ("Volume: the error that ioctl FS_IOC_GETFSLABEL ends with, only when it does", "named", "errno name", "reader"),
    "reiser3:statfs_bsize": ("Volume: statfs f_bsize; pairs with the fact reiser3:super.bs", "number", "bytes", "reader"),
    "reiser3:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "reiser3:statfs_blocks": ("Volume: statfs f_blocks (super.c reiserfs_statfs: the block count less the bitmap blocks)", "number", "blocks", "reader"),
    "reiser3:statfs_bfree": ("Volume: statfs f_bfree: s_free_blocks", "number", "blocks", "reader"),
    "reiser3:statfs_bavail": ("Volume: statfs f_bavail", "number", "blocks", "reader"),
    "reiser3:statfs_files": ("Volume: statfs f_files, always 0", "number", "count", "reader"),
    "reiser3:statfs_ffree": ("Volume: statfs f_ffree, always 0", "number", "count", "reader"),
    "reiser3:statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "reiser3:statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "reiser3:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount", "named", "list of option words as the driver prints them", "reader"),
    "reiser3:format": ("Volume: the format of the superblock as the driver names it in the kernel log at the mount", "text", "3.5 or 3.6", "reader"),
    "reiser3:hash": ("Volume: the hash of names as the driver names it in the kernel log at the mount; pairs with the fact reiser3:super.hash", "named", "tea, rupasov or r5", "reader"),
    "reiser3:replayed": ("Volume: transactions that the mount replayed, from the kernel log; pairs with the fact reiser3:log.waiting", "number", "count", "reader"),
}
HASHES = {1: "tea", 2: "rupasov", 3: "r5"}
ATTRS = {"sync", "immutable", "append", "nodump", "noatime", "compress", "secrm", "unrm", "notail"}


def compare(lines, facts, view):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `view`: its volume record."""
    dis, vol = [], facts["volume"]
    if view.get("state") in ("refused", "hangs", "crashes"):
        return dis

    def differ(path, fact, a, b):
        if a != b:
            dis.append({"path": path, "fact": fact, "view": a, "dump": b})

    v = lambda k: vol.get("reiser3:" + k)  # noqa: E731
    differ("/", "block size", view.get("reiser3:statfs_bsize"), v("super.bs"))
    if view.get("reiser3:format"):
        differ("/", "format", view["reiser3:format"], v("super.form"))
    if view.get("reiser3:hash") and v("super.hash"):
        differ("/", "hash", view["reiser3:hash"], HASHES.get(v("super.hash")))
    if view.get("reiser3:replayed") is not None:
        differ("/", "transactions to replay", view["reiser3:replayed"], v("log.waiting") or 0)
    by_path = {}
    for x in lines:                                            # a name that is not UTF-8: the view has its bytes beside it, the tally escapes in the path
        p = x["path"]
        if x.get("path_raw"):
            p = bytes.fromhex(x["path_raw"]).decode("utf-8", "backslashreplace")
        elif x.get("name_raw"):
            p = p[:p.rindex("/") + 1] + bytes.fromhex(x["name_raw"]).decode("utf-8", "backslashreplace")
        by_path[p] = x
    unread = [p.rstrip("/") + "/" for p, x in by_path.items() if (x.get("errors") or {}).keys() & {"lstat", "readdir"}]
    for f in facts["objects"]:
        p, g = f["path"], lambda k, d=None, f=f: f.get("reiser3:" + k, d)  # noqa: E731
        x = by_path.pop(p, None)
        if any(p.startswith(u) for u in unread):
            continue
        if x is None:                                          # of two entries with one name the driver opens the first, whichever it lists
            if not g("name.slash") and not re.search(r"<\d+>$", p):
                dis.append({"path": p, "fact": "entry", "view": "not shown", "dump": "present"})
            continue
        if x.get("mode_octal") is None or g("inode.error"):    # the errors say it
            continue
        differ(p, "type", x["type"], {"char": "chardev", "block": "blockdev"}.get(g("inode.type"), g("inode.type")))
        differ(p, "permissions", int(x["mode_octal"], 8) & 0o7777, int(g("inode.perm"), 8))
        differ(p, "owner", [x["owner"]["uid"], x["owner"]["gid"]], [g("inode.uid"), g("inode.gid")])
        differ(p, "size", x["size"], g("inode.size"))
        differ(p, "nlink", x["nlink"], g("inode.nlink"))
        if x.get("reiser3:rdev") is not None:
            differ(p, "rdev", list(x["reiser3:rdev"]), [g("inode.major"), g("inode.minor")])
        if x["type"] == "symlink" and x.get("target") is not None:
            differ(p, "target_bytes", len(bytes.fromhex(x["target_raw"])) if x.get("target_raw") else len(x["target"].encode()), g("sym.bytes", 0))
        if x.get("reiser3:flags") is not None:
            differ(p, "attributes", sorted(set(x["reiser3:flags"]) & ATTRS), sorted(set(g("inode.attrs") or []) & ATTRS))
        empty = g("acl.empty") or 0
        if "xattrs" in x:
            differ(p, "xattrs", len(x.get("xattrs") or {}), (g("xattr.count") or 0) - bool(empty))
    for p, x in by_path.items():
        if x.get("mode_octal") is None and v("tree.bad"):      # the driver lists the name and finds no object, and so does the tally
            continue
        if not any(p.startswith(u) for u in unread) and len(facts["objects"]) < 20000:
            dis.append({"path": p, "fact": "entry", "view": "present", "dump": "no entry of this name"})
    return dis


def is_old(dev):
    """Whether a disk in the VM holds a 3.5 volume."""
    if not dev.startswith("/dev/") or not os.path.exists(dev):
        return False
    with open(dev, "rb") as f:
        for at in (8192, 65536):
            f.seek(at)
            sb = f.read(512)
            if sb[52:60] == b"ReIsErFs":
                return True
            if sb[52:61] in (b"ReIsEr2Fs", b"ReIsEr3Fs"):
                return sb[52:61] == b"ReIsEr3Fs" and sb[72:74] == bytes(2)
    return False


def log_outside(dev):
    """Whether the superblock on `dev` says that the log is not in the volume."""
    try:
        with open(dev, "rb") as f:
            f.seek(SUPER)
            b = f.read(76)
    except OSError:
        return False
    first, number = struct.unpack_from("<II", b, 12) if len(b) == 76 else (1, 0)
    return b[52:58] == b"ReIsEr" and (first == 0 or number != 0)


def list_by_name():
    """From here on os.listxattr asks for the access lists one by one. The driver's own listing compares them with names that it copies from the folder without an
    end (xattr.c listxattr_filler, posix_acl_type), so it leaves one out as what lay in memory behind it has it; and it lists a list without entries, for which it
    has no value (ENODATA)."""
    real = getattr(os, "listxattr", None)
    if real is None or getattr(real, "by_name", False):
        return

    def listed(p, *, follow_symlinks=True):
        out = [n for n in real(p, follow_symlinks=follow_symlinks) if not n.startswith("system.posix_acl_")]
        for n in ("system.posix_acl_access", "system.posix_acl_default"):
            try:
                os.getxattr(p, n, follow_symlinks=follow_symlinks)
                out.append(n)
            except OSError as e:
                if e.errno not in (errno.ENODATA, errno.EOPNOTSUPP):
                    out.append(n)                              # it is there and cannot be read
        return out
    listed.by_name = True
    os.listxattr = listed


class Reiserfs(formats.Format):
    PACKAGES = ("reiserfsprogs",)
    MOUNT_TYPE = "reiserfs"                                    # the driver's name; the set is called reiser3
    PLAIN_FLAGS = {"mkreiserfs": ("-f", "-q")}
    START_SIZE = 12 << 20
    CONTENT_STREAM = 2
    READER_OPTIONS = ("ro", "user_xattr", "acl")               # rules.md section 3; attrs where the design mounts with it
    CASE_FOLDERS = False                                       # many cases are a state of the volume, its tree or its log
    ENTRY_VALUES = ("statx", "generation")
    STEP_TOOLS = ("chgrp", "mkreiserfs")
    HOST_TOOLS = ("reiserfstune",)
    # `REISERFS warning (device vda): ...`; the lines of level info say what a mount does. The driver greets each mount with a warning that it will be removed
    KERNEL_PROBLEMS = r"(?i:reiserfs) (?:warning|error|panic|abort)(?!.*filesystem is deprecated)|(?i:reiserfs):? .*(?:corrupt|vs-\d+)"
    DRIVER_CREATED = ("/",)
    VOLUME_RECOUNTED = ("reiser3:replayed",)
    REGISTRY = REGISTRY
    READERS = {"grub2-read.py": {"reader": "grub2", "version": "2.14", "origin": "tool", "role": "reader"},
               "grub-legacy-read.py": {"reader": "grub-legacy", "version": "0.97", "origin": "tool", "role": "reader"},
               "libreiserfs-read.py": {"reader": "libreiserfs", "version": "0.3.0.5", "origin": "tool", "role": "reader"},
               **{f"linux-{v}": {"reader": "linux", "version": v, "origin": "system", "role": "reader"} for v in ("2.2.19", "2.4.37.11", "2.6.20", "6.12-arm64", "6.12", "5.10")}}

    def tool_env(self, prefixes):
        return {"TZ": "UTC", "LC_ALL": "C.UTF-8"}

    # ---- steps
    def host_argv(self, el, argv, step, img):
        """`$REISERFSEDIT $IMG -- EDIT ...`: the field editor on the unmounted image."""
        if argv[0] == "$REISERFSEDIT":
            if len(argv) < 4 or "--" not in argv:
                raise el.Fatal(f"host step $REISERFSEDIT: `$REISERFSEDIT $IMG -- EDIT ...`: {' '.join(argv)[:120]}")
            return ["python3", str(EDITOR), *argv[1:]]
        return None

    def content_steps(self, argv):
        """What ops.py's commands do to the bytes of files."""
        from contents import view_path
        if Path(argv[0]).name not in ("$OPS", "ops.py"):
            return []
        spec = importlib.util.spec_from_file_location("reiserfs_ops", HERE / "ops.py")
        ops = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(ops)
        a, val = ops.options(argv[1:])
        out = []
        for op, p, *x in ops.plan(a, val) or ():
            p = view_path(p)
            gen = {"stream": int(val.get("--stream", 2)), "seed": val.get("--seed"), "identity": p}
            if op == "write" or op == "again":
                out += [("size", p, 0)] * (op == "again") + [("write", p, [(0, x[0])], dict(gen, identity=p if x[1] == "1" else f"{p}#{x[1]}"))]
            elif op == "piece":
                out.append(("write", p, [(x[0], x[1])], gen))
            elif op == "folder":
                out.append((op, p))
            elif op in ("remove", "rawname"):                  # two raw names can have one path in the view, so the map has neither
                out.append(("remove", p))
            elif op == "rename":
                out.append(("move", p, view_path(x[0])))
        return out

    # ---- the driver
    def view_options(self, mount):
        return ["ro", "user_xattr", "acl", *(o for o in mount if o == "attrs" or o.startswith("jdev="))]

    def reader_options(self, mount):
        return self.view_options(mount)

    def open_commands(self, dev, mnt, mtype, options):
        """A log on another disk: the VM's second one. A 3.5 volume has no attributes, and the driver refuses it with options about them."""
        list_by_name()
        options = [re.sub(r"^jdev=/dev/log$", "jdev=/dev/vdb", o) if os.path.exists("/dev/vdb") else o for o in options]
        if is_old(dev):
            options = [o for o in options if o not in ("user_xattr", "acl", "attrs")]
        if os.path.exists("/dev/vdb") and log_outside(dev) and not any(o.startswith("jdev=") for o in options):
            options = [*options, "jdev=/dev/vdb"]
        made = [["mknod", "/dev/log", "b", "3", "64"]] if dev == "$DEV" and "jdev=/dev/log" in options else []   # the machine of a 2.6 kernel makes a disk's node when it mounts it
        return made + super().open_commands(dev, mnt, mtype, options)

    def entry_values(self, vm, path, kind, fd, guard):
        """The attribute flags. Without the mount option attrs, and on a 3.5 volume, the driver has none to give (ENOTTY), which is no error of the object."""
        import fcntl
        if fd is None or kind not in ("file", "dir"):
            return {"reiser3:flags": None}
        try:
            return {"reiser3:flags": vm.names(struct.unpack("<I", fcntl.ioctl(fd, 0x80086601, bytes(4)))[0], self.INODE_FLAGS)}
        except OSError as e:
            if e.errno != 25:
                raise
            return {"reiser3:flags": None}

    def volume_values(self, vm):
        """Label and UUID, which the driver does not report, from the superblock of the device; what the driver said at the mount, from the kernel log."""
        out = {"label": None, "uuid": None, "reiser3:format": None, "reiser3:hash": None, "reiser3:replayed": 0}
        with open(vm.DEV, "rb") as f:
            sbs = []
            for place in (8192, SUPER):
                f.seek(place)
                sbs.append(f.read(512))
        b = next((x for x in sbs if x[52:58] == b"ReIsEr"), None)
        log = [x for x in vm.kernel_log() if "eiser" in x or "EISER" in x]
        start = max((i for i, x in enumerate(log) if re.search(r'found reiserfs format', x)), default=0)
        for x in log[start:]:
            for key, rx in (("format", r'found reiserfs format "(3\.\d)"'), ("hash", r"Using (\w+) hash")):
                m = re.search(rx, x)
                if m:
                    out["reiser3:" + key] = m[1]
            m = re.search(r"replayed (\d+) transactions", x)
            if m:
                out["reiser3:replayed"] = int(m[1])
        if b and out["reiser3:format"] == "3.6":
            label, raw = vm.text_raw(b[100:116].split(b"\0")[0])
            out.update(label=label or None, **({"label_raw": raw} if raw else {}))
            u = b[84:100].hex()
            out["uuid"] = f"{u[:8]}-{u[8:12]}-{u[12:16]}-{u[16:20]}-{u[20:]}" if any(b[84:100]) else None
        return out

    def read_case(self, vm, case):
        """Everything in the case's folder, or, for a case without one (a state of the volume, an entry of the root), the whole tree. The engine opens no object of an unknown type;
        its content is what the driver has to refuse."""
        if any(os.path.lexists(p) for p in vm.case_dirs(case)):
            word = vm.read_subject(case)
            if case == "REISER3-CHK-STAT-010":
                os.close(os.open(os.path.join(vm.case_dirs(case)[0], "file-of-unknown-type"), os.O_RDONLY | os.O_NONBLOCK))
            return word
        return "error-on-access" if vm.read_objects([vm.MNT]) else "reads-as-valid"

    def case_lines(self, lines, case, folder):
        """A case without a folder is the whole view."""
        return super().case_lines(lines, case, folder) or lines

    # ---- dump, oracle, checker
    def dump_commands(self, el, disks, numbers):
        return [["debugreiserfs", *(["-j", disks[1]] if len(disks) > 1 else []), disks[0]], ["debugreiserfs", "-d", disks[0]]]

    def unread_blocks(self, line, facts):
        """The driver has no FIEMAP; old bytes behind a size are the facts ext.rest and tail.rest, which the case rules ask for."""
        return []

    def oracle(self, lines, facts, volume):
        return compare(lines, facts, volume)

    def check(self, el, img, others, volume):
        """`reiserfsck --check`, which changes nothing but replays the log."""
        r = el.run_tool(["reiserfsck", "--check", "-y", *(["-j", str(others[0][0])] if others else []), str(img)])
        state = "abort" if r.get("ended") or r["exit"] in (4, 8, 16) else "clean" if r["exit"] == 0 else "report-only"
        return {"runs": [r], "state": state, "repaired": False}

    def reader_result(self, case, run):
        """outside-proof.py writes a run per case, whose last words are the case and what the program did."""
        m = re.search(r"^(\S+) ([a-z-]+)$", (run.get("output") or [""])[0])
        return m[2] if m and m[1] == case else None

    def plain_volumes(self):
        """The forms, block sizes and hashes that mkreiserfs writes."""
        return [(["mkreiserfs", "-f", "-f", "-q", *o, "$IMG"], size << 20) for o, size in
                ((["--format", "3.6"], 64), (["--format", "3.5"], 64), (["--format", "3.6", "-s", "513"], 12), (["--format", "3.6", "-b", "1024"], 64), (["--format", "3.6", "-b", "8192"], 128), (["--format", "3.6", "-h", "tea"], 64),
                 (["--format", "3.6", "-h", "rupasov"], 64), (["--format", "3.5", "-s", "1000"], 64))]


FORMAT = Reiserfs()
