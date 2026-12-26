"""SquashFS's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): the two tool sets and the kernel
driver, the field editor as a host step, unsquashfs's dump, the second oracle over the tally's facts (catalog/squashfs/rules.md
section 3). The format has no checker. The host's part and the build VM's; imported, not run. `linux:` sources are v7.3 fs/squashfs.
"""
import ctypes
import datetime
import errno
import json
import os
import re
import stat
import struct
import subprocess
import sys
from pathlib import Path

import formats

EDITOR = Path(__file__).resolve().with_name("sqfsedit.py")
READ_OPTIONS = ("offset", "loop")    # the mount options that change what is read: a volume at an offset in its file, by a loop device
OVERFLOW_ID = 65534                  # what the kernel shows for an id it cannot map: 0xFFFFFFFF (linux:include/linux/uidgid.h)
NONE32 = 0xFFFFFFFF
FILEID_INO32_GEN = 1                 # linux:include/linux/exportfs.h
AT_FDCWD, O_PATH = -100, 0o10000000
HANDLES_MAX = 70000                  # inode numbers asked for by handle; more are said not to have been asked
TYPES = {stat.S_IFREG: "file", stat.S_IFDIR: "dir", stat.S_IFLNK: "symlink", stat.S_IFCHR: "chardev", stat.S_IFBLK: "blockdev",
         stat.S_IFIFO: "fifo", stat.S_IFSOCK: "socket"}

# The registry text of the view's scoped keys (rules.md section 8): key -> (meaning, kind, encoding, source). Every key of the view
# comes from the driver; the disk's own values are the tally's facts (catalog/squashfs/facts.md).
REGISTRY = {
    "squashfs:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "squashfs:blocks": ("Entry: statx stx_blocks (inode.c squashfs_read_inode: a basic file's size, an extended file's size less its field sparse, 0 for every other type, plus the size field of its attribute list); pairs with the facts squashfs:file.size, file.sparse and xattr.size", "number", "512-byte units", "reader"),
    "squashfs:blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "squashfs:rdev": ("Entry: statx rdev major and minor, for a device node, null otherwise; pairs with the facts squashfs:dev.major and dev.minor", "number", "[major, minor]", "reader"),
    "squashfs:handle": ("Entry: what the volume's export table gives for the inode number of this entry: the inode that open_by_handle_at opens for a handle of that number (export.c squashfs_fh_to_dentry), asked on a fresh mount before any path is read. An error by its name; null in a volume without an export table", "object", "[inode number, type, size] or [errno name]", "reader"),
    "squashfs:handles": ("Volume: the same for every inode number from 1 to the superblock's inode count: how many were asked, how many gave an inode, the errors by name, and the numbers whose inode has another number (at most 64). Null without an export table (the driver then opens no handle)", "object", "{asked, opened, errors: {name: count}, other: [[number, inode number]]}, not_asked: N when there are more than 70000", "reader"),
    "squashfs:statfs_bsize": ("Volume: statfs f_bsize (super.c squashfs_statfs: block_size); pairs with the fact squashfs:sb.block_size", "number", "bytes", "reader"),
    "squashfs:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "squashfs:statfs_blocks": ("Volume: statfs f_blocks (bytes_used in blocks, rounded up); pairs with the fact squashfs:sb.bytes_used", "number", "blocks", "reader"),
    "squashfs:statfs_bfree": ("Volume: statfs f_bfree (always 0)", "number", "blocks", "reader"),
    "squashfs:statfs_bavail": ("Volume: statfs f_bavail (always 0)", "number", "blocks", "reader"),
    "squashfs:statfs_files": ("Volume: statfs f_files (inodes); pairs with the fact squashfs:sb.inodes", "number", "count", "reader"),
    "squashfs:statfs_ffree": ("Volume: statfs f_ffree (always 0)", "number", "count", "reader"),
    "squashfs:statfs_namemax": ("Volume: statfs f_namemax (SQUASHFS_NAME_LEN, 256)", "number", "bytes", "reader"),
    "squashfs:statfs_flags": ("Volume: statfs f_flag of the view mount", "named", "list of ST_* names, lowercase", "reader"),
    "squashfs:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c squashfs_show_options)", "named", "list of option words as the driver prints them", "reader"),
}


def iso(sec):
    """A time as the view writes it (vmjob.py iso)."""
    t = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=sec)
    return f"{t.year:04d}-{t.month:02d}-{t.day:02d}T{t.hour:02d}:{t.minute:02d}:{t.second:02d}.000000000Z"


def expected_blocks(g):
    """st_blocks as linux:inode.c squashfs_read_inode makes it, from an object's facts."""
    n = 0
    if g("inode.type") == "file":
        size = g("file.size")
        n = ((size - 1) >> 9) + 1 if not g("inode.extended") else ((size - g("file.sparse") + 511) % (1 << 64)) >> 9
    if g("xattr.id") is not None and g("xattr.size") is not None:
        n += ((g("xattr.size") - 1) % (1 << 32) >> 9) + 1
    return n


def compare(lines, facts, view):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `view`: its volume record."""
    dis, vol = [], facts["volume"]

    def differ(path, fact, a, b):
        if a != b:
            dis.append({"path": path, "fact": fact, "view": a, "dump": b})

    if view.get("state") in ("refused", "hangs", "crashes"):
        return dis
    v = lambda k: vol.get("squashfs:" + k)  # noqa: E731
    differ("/", "block_size", view.get("squashfs:statfs_bsize"), v("sb.block_size"))
    differ("/", "blocks", view.get("squashfs:statfs_blocks"), ((v("sb.bytes_used") - 1) >> v("sb.block_log")) + 1)
    differ("/", "files", view.get("squashfs:statfs_files"), v("sb.inodes"))
    differ("/", "export", view.get("squashfs:handles") is not None, v("sb.start.export") is not None)
    by_path, by_number = {}, {}
    for f in facts["objects"]:
        for p in [f["path"], *(f.get("squashfs:inode.other_names") or [])]:
            by_path.setdefault(p, f)
        by_number.setdefault(f["squashfs:inode.number"], f)
    endless = tuple(x["path"].rstrip("/") + "/" for x in lines if re.match("OVER_|ENTRIES_REPEAT|HANGS|CRASHES", (x.get("errors") or {}).get("readdir", "")))
    shown = set()
    for line in lines:
        p, errors = line["path"], line.get("errors") or {}
        shown.add(p)
        f = by_path.get(p) or by_number.get(line.get("object"))
        if f is None:
            dis.append({"path": p, "fact": "entry", "view": "present", "dump": "no inode of this path or number"})
            continue
        if line.get("object") is None:                         # not even lstat: the errors say it
            continue
        g = lambda k: f.get("squashfs:" + k)  # noqa: E731
        differ(p, "object", line["object"], g("inode.number"))
        differ(p, "type", line["type"], g("inode.type"))
        differ(p, "permissions", int(line["mode_octal"], 8) & 0o7777, g("inode.mode") & 0o7777)
        for who in ("uid", "gid"):
            n = g("inode." + who)
            differ(p, who, line["owner"][who], OVERFLOW_ID if n == NONE32 else n)
        differ(p, "nlink", line["nlink"], 1 if g("inode.kind") == 2 else g("inode.nlink"))   # a basic file has no such field
        for t in ("atime", "mtime", "ctime"):
            differ(p, t, line[t], iso(g("inode.mtime")))
        size = g("file.size") if line["type"] == "file" else g("dir.file_size") if line["type"] == "dir" else \
            g("symlink.size") if line["type"] == "symlink" else 0
        differ(p, "size", line["size"], size)
        differ(p, "blocks", line["squashfs:blocks"], expected_blocks(g))
        if line["type"] in ("chardev", "blockdev"):
            differ(p, "rdev", line["squashfs:rdev"], [g("dev.major"), g("dev.minor")])
        if line["type"] == "symlink" and "readlink" not in errors and (g("symlink.target") is not None or g("symlink.target_hex") is not None):
            raw = bytes.fromhex(g("symlink.target_hex")) if g("symlink.target_hex") is not None else g("symlink.target").encode()
            differ(p, "target", line.get("target_raw") or line["target"].encode("utf-8").hex(), raw.split(b"\0")[0].hex())   # a link ends at a 0 byte
        if line.get("content") and line["type"] == "file" and g("file.hole_ranges_left") is None:
            differ(p, "holes", [[h["offset"], h["length"]] if isinstance(h, dict) else list(h) for h in line["content"]["holes"]], g("file.hole_ranges") or [])
        if "listxattr" not in errors and not any(e.startswith("getxattr") for e in errors):
            seen = line.get("xattrs") or {}
            known = [x for x in g("xattr.list") or [] if x[0].split(".")[0] in ("user", "trusted", "security")]
            if g("xattr.no_table") is None and g("xattr.list_left") is None:
                first = dict(reversed([tuple(x) for x in known]))  # of a name that is there twice the driver gives the first
                differ(p, "xattrs", sorted([n, x["bytes"]] for n, x in seen.items()), sorted([n, s] for n, s in first.items()))
    for f in facts["objects"]:
        names = [f["path"], *(f.get("squashfs:inode.other_names") or [])]
        for p in names:
            if not p.startswith("<") and p not in shown and not (endless and p.startswith(endless)):
                dis.append({"path": p, "fact": "entry", "view": "not shown", "dump": "present"})
    return dis


class Handle(ctypes.Structure):
    _fields_ = [("handle_bytes", ctypes.c_uint), ("handle_type", ctypes.c_int), ("f_handle", ctypes.c_ubyte * 8)]


LOOKED_UP = {"SQUASHFS-NAME-016": ("c",)}   # names that a case's listing leaves out and its record expects an error of


class Squashfs(formats.Format):
    PACKAGES = ("squashfs-tools", "squashfs-tools-ng")
    TAGS = {"squashfs-tools": "{}"}
    CONTENT_STREAM = 2
    READ_ONLY = True                 # the driver cannot write; the format commands write a volume whole
    CASE_FOLDERS = False             # many cases are a state of the volume or need the tree the writer was given
    ENTRY_VALUES = ("statx",)        # the driver has no FS_IOC_GETFLAGS, GETVERSION, FSGETXATTR, FIEMAP or FIBMAP
    # the driver's lines: squashfs.h ERROR (`SQUASHFS error: `) and WARNING (`SQUASHFS: `). What stops a mount goes by errorf (`squashfs: ...`): the
    # mount fails, which is the word `refuses`
    KERNEL_PROBLEMS = r"SQUASHFS error: |SQUASHFS: "
    # decompressor.c: a compressor the kernel was built without is no verdict; lzma no Linux kernel has (decompressor.c squashfs_lzma_unsupported_comp_ops):
    # that refusal is the driver's word for the volume
    CANNOT_RUN = r'Filesystem uses "(?!(?:lzma|unknown)")\w+" compression\. This is not supported'
    REGISTRY = REGISTRY

    def tool_env(self, prefixes):
        return {"TZ": "UTC", "LC_ALL": "C.UTF-8"}              # unsquashfs prints local times, and names in the locale's characters

    # ---- steps
    def host_argv(self, el, argv, step, img):
        """`$SQFSEDIT $IMG COMMAND ...`: the field editor (scripts/sqfsedit.py) on the unmounted image."""
        if argv[0] != "$SQFSEDIT":
            return None
        if len(argv) < 3 or argv[1] != str(img):
            raise el.Fatal(f"host step $SQFSEDIT: `$SQFSEDIT $IMG COMMAND ...`: {' '.join(argv)[:120]}")
        return ["python3", str(EDITOR), *argv[1:]]

    def geometry(self, el, img):
        """What the writer chose by itself."""
        import tally_squashfs as ts
        v = ts.facts(str(img))["volume"]
        return {k: v.get("squashfs:" + k) for k in ("sb.compression", "sb.block_size", "sb.inodes", "sb.fragments", "sb.no_ids", "sb.bytes_used")}

    # ---- the driver
    def view_options(self, mount):
        return ["ro"] + [o for o in mount if o.split("=", 1)[0] in READ_OPTIONS]

    def view(self, vm, seed):
        """The walk and the volume's record, then, on a mount of its own, every inode number by handle: the driver keeps an inode by its number
        (export.c squashfs_export_iget: iget_locked), so what the walk read would answer for the table, and the other way round."""
        lines, volume = vm.walk(), vm.volume()
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            opts = next(x.split()[5] for x in f if x.split()[4] == vm.MNT)
        by_number, record = {}, None
        if volume.get("squashfs:statfs_files"):
            vm.step("access", "volume", "open_by_handle_at")
            source = next(x.split() for x in Path("/proc/self/mounts").read_text().splitlines() if x.split()[1] == vm.MNT)[0]
            loop = Path("/sys/block", Path(source).name, "loop")    # goes with its mount: the next one makes its own
            if loop.is_dir():
                opts += f",loop,offset={(loop / 'offset').read_text().strip()}"
                source = (loop / "backing_file").read_text().rstrip("\n")
            for argv in (["umount", vm.MNT], ["mount", "-t", vm.MTYPE, "-o", opts, source, vm.MNT]):
                r = subprocess.run(argv, capture_output=True, text=True)
                if r.returncode:
                    raise RuntimeError(f"{' '.join(argv)}: {r.stderr.strip()}")
            by_number, record = self.handles(vm, volume["squashfs:statfs_files"])
        for x in lines:
            x["squashfs:handle"] = by_number.get(x.get("object"))
        volume["squashfs:handles"] = record
        return lines, volume

    def handles(self, vm, count):
        libc = ctypes.CDLL(None, use_errno=True)
        libc.syscall.restype = ctypes.c_long
        at = os.open(vm.MNT, os.O_RDONLY | os.O_DIRECTORY)
        out, errors, other, opened = {}, {}, [], 0
        try:
            for n in range(1, min(count, HANDLES_MAX) + 1):
                h = Handle(8, FILEID_INO32_GEN, (ctypes.c_ubyte * 8)(*struct.pack("<II", n, 0)))
                fd = libc.open_by_handle_at(at, ctypes.byref(h), O_PATH)
                if fd < 0:
                    e = ctypes.get_errno()
                    name = errno.errorcode.get(e, f"E{e}")
                    out[n], errors[name] = [name], errors.get(name, 0) + 1
                    continue
                try:
                    st = os.fstat(fd)
                finally:
                    os.close(fd)
                opened += 1
                out[n] = [st.st_ino, TYPES.get(stat.S_IFMT(st.st_mode), "other"), st.st_size]
                if st.st_ino != n and len(other) < 64:
                    other.append([n, st.st_ino])
                vm.tick()
        finally:
            os.close(at)
        if not opened and set(errors) == {"ESTALE"}:           # no export operations, so no table (linux:fs/fhandle.c says ESTALE for each)
            return {}, None
        left = count - min(count, HANDLES_MAX)
        return out, {"asked": min(count, HANDLES_MAX), "opened": opened, "errors": errors, "other": other, **({"not_asked": left} if left else {})}

    def read_case(self, vm, case):
        """rules.md section 3: everything in the case's folder, or, for a case without one (a state of the volume), the whole tree: the engine
        would take the mount alone for its read. A folder that the volume has for other cases and not for this one is said by the design."""
        if os.path.lexists(f"{vm.MNT}/cases/{self.case_folder(case, self.MOUNT_TYPE)}"):
            return vm.read_subject(case)
        # said as a word: the engine takes an OSError of a case without a folder for a folder that is missing, and the mount for its read
        errors = vm.read_objects([vm.MNT])
        for name in LOOKED_UP.get(case, ()):
            errors += vm.read_objects([f"{vm.MNT}/{name}"])
        return "error-on-access" if errors else "reads-as-valid"

    # ---- dump, oracle
    def plain_volumes(self):
        """Every compressor, block size and tool, over a tree with every kind of object."""
        tree = ("d=$(mktemp -d) && mkdir $d/s && cd $d/s && mkdir -p a/b empty && seq 1 60000 > a/big && printf x > a/b/one && seq 1 900 > mid && : > none && "
                "ln -s a/big link && mkfifo pipe && mknod blk b 8 1 && mknod chr c 1 3 && truncate -s 400000 holes && printf end >> holes && ln mid a/hard && "
                "for i in $(seq 1 40); do echo $i > a/b/file$i; done && chown -R 1000:100 a && setfattr -n user.k -v v mid && ")
        made = [f"mksquashfs . $0 -noappend -quiet -no-progress {o}" for o in (
            "", "-comp lzo", "-comp xz", "-comp lz4", "-comp zstd", "-b 4096", "-b 1048576", "-no-fragments", "-always-use-fragments -b 8192", "-no-exports",
            "-no-xattrs", "-noI -noD -noF -noX -noId", "-no-duplicates", "-all-root")]
        made += [f"gensquashfs -q -f -D . $0 {o}" for o in ("", "-x", "-c xz", "-c lz4", "-c zstd", "-b 4096", "-e")]
        made += [f"tar --xattrs -cf ../t . && {t}" for t in ("sqfstar -quiet -no-progress $0 < ../t", "tar2sqfs -q -f $0 < ../t")]
        return [(["sh", "-c", "export TZ=UTC; rm -f $0; " + tree + m, "$IMG"], 0) for m in made]

    def runs(self, el, img, *argvs):
        return [el.run_tool([el.tool("unsquashfs"), *a], cwd=img.parent) for a in argvs]

    @staticmethod
    def at_offset(img):
        """unsquashfs's option for a volume that does not begin at byte 0; a streamed image it finds no superblock of."""
        import tally_squashfs as ts
        at, streamed = ts.find_superblock(str(img))
        return ["-o", str(at)] if at and not streamed else []

    def dump(self, el, img, others, numbers, cmdfile):
        """`unsquashfs -s` (the superblock) and `-lln` (the tree). A broken volume's exit and messages stand in the dump. And, there being no
        checker's hook to do it in: the design's named mistakes must read this image differently (one_mistake)."""
        at, parts = self.at_offset(img), []
        for run in self.runs(el, img, [*at, "-s", img.name], [*at, "-lln", img.name]):
            text = "\n".join(run["output"])
            if not text.strip() and run["exit"] >= 0:
                raise el.Fatal(f"unsquashfs exit {run['exit']} and no output")
            parts.append("$ " + " ".join(["unsquashfs", *map(str, run["argv"][1:])]) + "\n" + text + "\n" + (f"# exit {run['exit']}\n" if run["exit"] else "")
                         + (f"# ended: {run['ended']}\n" if run.get("ended") else ""))
        design = el.CATALOG / "designs" / (re.sub(r"-img\d+\.\w+$", "", img.name) + ".json")
        if design.is_file():
            blind = one_mistake(img, json.loads(design.read_text(encoding="utf-8")))
            if blind:
                raise el.Fatal("the image does not show what case-shows.tsv says, a reader with the mistake reads the same: " + ", ".join(blind))
        return "".join(parts)

    def unread_blocks(self, line, facts):
        return []                                              # the format has no space that a file owns and no read returns

    def content_steps(self, argv):
        """What a source step of ops.py does to a file whose bytes $CONTENT wrote, and the files that say their own names; the design's
        `content` says the rest"""
        if Path(argv[0]).name not in ("$OPS", "ops.py"):
            return []
        from contents import view_path
        cmd, a, files = argv[1], argv[2:], []
        if cmd == "copy" and len(a) == 2:
            return [("copy", view_path(a[0]), view_path(a[1]))]
        if cmd == "named" or cmd == "numbered" and a[4][:1] == "@":
            sys.path.append(str(EDITOR.parent))
            import ops
            top = view_path(a[0]).rstrip("/")
            if cmd == "named":
                files = [(f"{top}/{n}", ops.named_size(a[1], k)) for k, n in enumerate(ops.names(a[2:]))]
            else:
                files = [(f"{top}/" + a[3].replace("{n}", str(int(a[1]) + k).zfill(len(a[1]))), ops.named_size(a[4][1:], k)) for k in range(int(a[2]))]
        out = []
        for p, size in files:
            out += [("grow", p, size)] if not size else [
                ("write", p + "\0whole", [(ops.NAMED_AT, size)], {"stream": 2, "seed": ops.SEED, "identity": p}),
                ("clone", p + "\0whole", p, ops.NAMED_AT, 0, size), ("remove", p + "\0whole")]
        return out

    def oracle(self, lines, facts, volume):
        return compare(lines, facts, volume)

    def check(self, el, img, others, volume):
        return None                                            # rules.md section 3: SquashFS has no checker

    def other_readers(self, el, img, others):
        """unsquashfs, not graded (rules.md section 3): the whole volume unpacked beside the copy."""
        return [[el.tool("unsquashfs"), "-n", *self.at_offset(img), "-d", f"unpacked-{img.stem}", img.name]]


def one_mistake(img, design):
    """The cases of a design whose named mistake (case-shows.tsv, wrongreaders.py) changes nothing that is read, as texts"""
    if str(EDITOR.parent) not in sys.path:
        sys.path.append(str(EDITOR.parent))
    import wrongreaders                                        # here: the build VM needs none of it
    cases = {c for x in (design.get("source") or []) + (design.get("steps") or []) for c in x.get("case") or []}
    return [f"{c} ({r})" for c, r in wrongreaders.same(img, cases, design["slug"], unbroken(design))]


def unbroken(design):
    """The volume before the design's edits, which make-designs.py keeps; None for a design without edits. A reader that gives that
    volume's data shows nothing."""
    if not design.get("steps"):
        return None
    slug, work = design["slug"], EDITOR.parents[4] / ".corpus-work" / "squashfs" / "survey"
    m = re.fullmatch(r"squashfs-inv-([a-z]+-\d+)(?:-b(\d+))?", slug)
    base = work / "breaks" / f"{m[1].upper()}-b{m[2] or 0}.base" if m else work / "bases" / f"{slug}.first"
    if not base.is_file():
        raise RuntimeError(f"{base} is not there: make-designs.py {'breaks' if m else 'write'} makes it")
    return base


FORMAT = Squashfs()
