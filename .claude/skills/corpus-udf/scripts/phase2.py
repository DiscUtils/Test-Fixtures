"""UDF's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): udftools and the kernel driver, the
field editor as a host step, the dump, the second oracle over the tally's facts, and udfinfo's verdicts (catalog/udf/rules.md section
3). The host's part and the build VM's; imported, not run. `linux:` sources are v7.3 fs/udf.
"""
import ctypes
import datetime
import errno
import json
import os
import re
import struct
import sys
from pathlib import Path

import formats
import tally_udf as tu

EDITOR = Path(__file__).resolve().with_name("udfedit.py")
# include/uapi/linux/udf_fs_i.h: _IOR('l', 0x40, int), _IOR('l', 0x41, void *), _IOR('l', 0x42, void *); include/uapi/linux/fs.h FIBMAP
UDF_GETEASIZE, UDF_GETEABLOCK, UDF_GETVOLIDENT, FIBMAP = 0x80046C40, 0x80086C41, 0x80086C42, 1
FIBMAP_MAX = 1 << 20                 # blocks of one file asked for; a longer file's map ends with {"not_read": blocks left}
OVERFLOW_ID = 65534                  # linux:super.c udf_init_fs_context: the owner where the disk says 0xFFFFFFFF, without uid=/gid=
MS_RDONLY, MS_REMOUNT = 1, 32
ENGINE_PROBLEMS = r"WARNING:|BUG:|Call Trace|I/O error, dev |attempt to access beyond end of device"   # envlib.PROBLEMS, which the VM has not
# the mount options that change how an existing volume is read (rules.md section 3); the others steer what the driver writes
READ_OPTIONS = ("novrs", "bs", "session", "lastblock", "anchor", "unhide", "undelete", "utf8", "iocharset", "uid", "gid", "umask", "mode", "dmode",
                "nostrict")

# The registry text of the view's scoped keys (rules.md section 8): key -> (meaning, kind, encoding, source). Every key of the view
# comes from the driver; the disk's own values are the tally's facts (catalog/udf/facts.md).
REGISTRY = {
    "udf:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "udf:blocks": ("Entry: statx stx_blocks (logicalBlocksRecorded, inode.c udf_read_inode); pairs with the fact udf:inode.blocks", "number", "512-byte units", "reader"),
    "udf:blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "udf:rdev": ("Entry: statx rdev major and minor, for a device node, null otherwise (the device specification attribute); pairs with the facts udf:ea.device_major and udf:ea.device_minor", "number", "[major, minor]", "reader"),
    "udf:ea_size": ("Entry: ioctl UDF_GETEASIZE (file.c udf_ioctl: lengthExtendedAttr); file and dir only, null otherwise; pairs with the fact udf:ea.length", "number", "bytes", "reader"),
    "udf:ea_block": ("Entry: ioctl UDF_GETEABLOCK (file.c udf_ioctl: the extended attribute space); file and dir only, null when it is empty", "text", "hex, as stored", "reader"),
    "udf:fibmap": ("Entry: ioctl FIBMAP of every block of the file size (inode.c udf_bmap); file only, null for data in the ICB, which the driver does not map; pairs with the fact udf:ad.runs. This is where a sparse file shows its holes: the driver has no SEEK_HOLE of its own, the generic answer is that the whole file is data, so content.holes is always [] and content.sha256 covers the zeros of the holes", "object", "list of {logical, physical, length} in blocks of the volume, unmapped blocks (holes) left out; {not_read: N} last when N more blocks were not asked for", "reader"),
    "udf:statfs_bsize": ("Volume: statfs f_bsize, the block size the mount settled on (the given bs=, else found from the device's logical block size upward); pairs with the fact udf:vol.block_size", "number", "bytes", "reader"),
    "udf:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "udf:statfs_blocks": ("Volume: statfs f_blocks (the length of the file set's partition, super.c udf_statfs); pairs with the fact udf:pd.length", "number", "blocks", "reader"),
    "udf:statfs_bfree": ("Volume: statfs f_bfree (super.c udf_count_free: the LVID's count, else the bitmap or table counted; 0 on a virtual partition)", "number", "blocks", "reader"),
    "udf:statfs_bavail": ("Volume: statfs f_bavail (f_bfree)", "number", "blocks", "reader"),
    "udf:statfs_files": ("Volume: statfs f_files (the LVID's files plus directories plus f_bfree); pairs with the facts udf:lvid.files and udf:lvid.dirs", "number", "count", "reader"),
    "udf:statfs_ffree": ("Volume: statfs f_ffree (f_bfree)", "number", "count", "reader"),
    "udf:statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "udf:statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "udf:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c udf_show_options)", "named", "list of option words as the driver prints them", "reader"),
    "udf:device_block_size": ("Volume: ioctl BLKSSZGET of the disk the volume was mounted from: the first block size a mount without bs= tries", "number", "bytes", "reader"),
    "udf:write_allowed": ("Volume: whether the driver allows a read-write mount: a remount to read-write (super.c udf_reconfigure) succeeds, or fails with EACCES because the volume can only be read (UDF_FLAG_RW_INCOMPAT)", "named", "yes or no", "reader"),
}


def mounted_block_size(vm):
    return os.statvfs(vm.MNT).f_bsize


def write_allowed(vm):
    """The driver's own word on a read-write open, asked by a remount of the read-only mount; the mount ends read-only again. The disk is
    a scratch copy: a successful remount marks the integrity descriptor open and closes it again."""
    libc = ctypes.CDLL(None, use_errno=True)

    def remount(flags):
        if libc.mount(b"none", os.fsencode(vm.MNT), None, MS_REMOUNT | flags, None) == 0:
            return None
        return ctypes.get_errno()
    e = remount(0)
    if e in (errno.EACCES, errno.EROFS):
        return False
    if e is not None:
        raise OSError(e, "remount read-write")
    e = remount(MS_RDONLY)
    if e is not None:
        raise OSError(e, "remount read-only")
    return True


def expected_free(vol):
    """What super.c udf_count_free makes of the volume facts; None: not known."""
    if vol.get("udf:vol.fsd_partition_kind") == "virtual":
        return 0
    n = vol.get("udf:lvid.base_free")
    if n not in (None, 0, tu.NONE32):
        return n
    if vol.get("udf:lvid.missing"):                            # UDF_FLAG_RW_INCOMPAT: udf_fill_partdesc_info loads no bitmap or table
        return 0
    return vol.get("udf:space.unalloc_bitmap_free") or vol.get("udf:space.unalloc_table_free") or 0


def iso_ns(ns):
    """A time as the view writes it (vmjob.py iso): outside the years 1 to 9999 `@<seconds>.<nsec>`, the value seconds plus nsec."""
    sec, nsec = divmod(ns, 10 ** 9)
    if not -62135596800 <= sec <= 253402300799:
        return f"@{sec}.{nsec:09d}"
    t = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=sec)
    return f"{t.year:04d}-{t.month:02d}-{t.day:02d}T{t.hour:02d}:{t.minute:02d}:{t.second:02d}.{nsec:09d}Z"


def compare(lines, facts, view):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `view`: its volume record."""
    dis, vol = [], facts["volume"]
    objects = {f["udf:inode.number"]: f for f in facts["objects"] if "udf:inode.number" in f}

    def differ(path, fact, a, b):
        if a != b:
            dis.append({"path": path, "fact": fact, "view": a, "dump": b})

    if view.get("state") in ("refused", "hangs", "crashes"):
        return dis
    endless = tuple(x["path"].rstrip("/") + "/" for x in lines if re.match("OVER_|ENTRIES_REPEAT|HANGS|CRASHES", (x.get("errors") or {}).get("readdir", "")))
    opts = dict((x.split("=", 1) + [True])[:2] for x in view.get("udf:mount_options") or [])
    ident = vol.get("udf:pvd.volume_ident")
    if ident:                                                  # an unreadable identifier the driver shows as 'InvalidName'
        differ("/", "label", view.get("label"), ident)
    differ("/", "block_size", view.get("udf:statfs_bsize"), vol.get("udf:vol.block_size"))
    if vol.get("udf:vol.fsd_partition_kind") in ("type1", "sparable"):
        differ("/", "blocks", view.get("udf:statfs_blocks"), vol.get("udf:pd.length"))
    free = expected_free(vol)
    differ("/", "free_blocks", view.get("udf:statfs_bfree"), free)
    differ("/", "files", view.get("udf:statfs_files"), ((vol.get("udf:lvid.files", 0) + vol.get("udf:lvid.dirs", 0)) % (1 << 32) + free) & 0xFFFFFFFFFFFFFFFF)   # super.c udf_statfs adds them as u32
    shown = set()
    for line in lines:
        p, f = line["path"], objects.get(line.get("object"))
        shown.add(p)
        if f is None:
            if line.get("object") is not None:
                dis.append({"path": p, "fact": "entry", "view": "present", "dump": "no file entry at its block"})
            continue
        if f.get("udf:inode.names", 1) == 1:
            differ(p, "path", p, f["path"])
        g = lambda k: f.get("udf:" + k)  # noqa: E731
        differ(p, "type", line["type"], g("inode.type"))
        if "umask" not in opts and ("dmode" if line["type"] == "dir" else "mode") not in opts:
            differ(p, "permissions", int(line["mode_octal"], 8) & 0o7777, g("inode.mode"))
        for who in ("uid", "gid"):
            if who not in opts:
                n = g("inode." + who)
                differ(p, who, line["owner"][who], OVERFLOW_ID if n == tu.NONE32 else n)
        # inode.c udf_read_inode: a directory counts one link more than its file entry
        differ(p, "nlink", line["nlink"], g("inode.links") + (line["type"] == "dir"))
        if line["type"] == "symlink":                          # symlink.c udf_symlink_getattr: the length of the target shown
            differ(p, "target", line["target"], g("symlink.target") or "")
        else:
            differ(p, "size", line["size"], g("inode.size"))
        differ(p, "blocks", line["udf:blocks"], g("inode.blocks") * (vol["udf:vol.block_size"] // 512))
        if line["type"] in ("chardev", "blockdev"):
            differ(p, "rdev", line["udf:rdev"], [g("ea.device_major"), g("ea.device_minor")])
        if line.get("udf:ea_size") is not None:
            differ(p, "ea_length", line["udf:ea_size"], g("ea.length"))
        if line.get("udf:fibmap") is not None and not any("not_read" in r for r in line["udf:fibmap"]):
            differ(p, "extents", [[r["logical"], r["physical"], r["length"]] for r in line["udf:fibmap"]], g("ad.runs") or [])
        for t in ("atime", "mtime", "ctime"):
            differ(p, t, line[t], iso_ns(g("time." + t)))
    for f in facts["objects"]:
        if not f["path"].startswith("<") and not f.get("udf:inode.refused") and f["path"] not in shown and not (
                endless and f["path"].startswith(endless)):    # no part of a list that goes round is shown
            dis.append({"path": f["path"], "fact": "entry", "view": "not shown", "dump": "present"})
    return dis


def info_argv(el, disk, facts=None):
    """udfinfo on a disk, told the block size the view mounts with (the oracle holds the tally's against the driver's), and the start
    block of a volume that begins at a later session, as a reader is given session=. Without a volume found it searches itself."""
    facts = facts or {}
    bs, session = facts.get("udf:vol.block_size"), facts.get("udf:vol.session")
    return [el.tool("udfinfo"), *([f"--startblock={session}"] if session else []), *([f"--blocksize={bs}"] if bs else []), disk]


class Udf(formats.Format):
    PACKAGES = ("udftools",)
    READERS = {"7z": {"reader": "7zip"}}                        # 7-Zip, an outside reader; its package is not udftools
    CONTENT_STREAM = 2
    TOOL_ROWS = ("genisoimage",)                                # Ubuntu's package: the format command of a bridge volume, never on PATH
    START_SIZE = 2 << 20
    READER_OPTIONS = ("ro",)         # rules.md section 3: a read-only mount; whether a read-write one is allowed is asked of it
    ENTRY_VALUES = ("statx",)        # the driver has no FS_IOC_GETFLAGS, GETVERSION, FSGETXATTR or FIEMAP
    CASE_FOLDERS = False             # many cases are a state of the volume, and the driver cannot write several kinds of volume
    HOST_TOOLS = ("udflabel", "mkudffs")
    FORMAT_ENV_NAMES = ("MALLOC_PERTURB_",)                    # glibc fills what malloc returns: bytes a formatter never set show
    OBSERVED_VOLUME = ("udf:write_allowed",)                    # a stronger word can hide it
    # the driver's error and warning lines (udfdecl.h udf_err, udf_warn: `UDF-fs: error (device vda): function: ...`) and the
    # ones unicode.c, directory.c and super.c print without them. Not: `No VRS found` and `No anchor found`, which a mount without
    # bs= logs for every block size it tries before the right one (super.c udf_fill_super); where they are the end, the mount fails.
    KERNEL_PROBLEMS = (r"UDF-fs: (?:error|warning) \(device [^)]*\): (?!udf_load_vrs: No (?:VRS|anchor) found)"
                       r"|UDF-fs: (?:Failed to read VAT inode from the last recorded block|unknown compression code|incorrect (?:filename length|dstring lengths|volume identification)|\w+: invalidparms)")
    PLAIN_FLAGS = {"mkudffs": ("--utf8",), "mkfs.udf": ("--utf8",)}
    REGISTRY = REGISTRY

    def tool_env(self, prefixes):
        """udfinfo prints names in the locale's character set (main.c: setlocale, nl_langinfo)."""
        return {"LC_ALL": "C.UTF-8"}

    # ---- steps
    def host_argv(self, el, argv, step, img):
        """`$UDFEDIT $IMG COMMAND ...`: the field editor (scripts/udfedit.py) on the unmounted image."""
        if argv[0] != "$UDFEDIT":
            return None
        if len(argv) < 3 or argv[1] != str(img):
            raise el.Fatal(f"host step $UDFEDIT: `$UDFEDIT $IMG COMMAND ...`: {' '.join(argv)[:120]}")
        return ["python3", str(EDITOR), *argv[1:]]

    def geometry(self, el, img):
        """The choices mkudffs makes from the size: which anchors, how long the sequences are."""
        v = tu.facts(str(img))["volume"]
        return {k: v.get("udf:" + k) for k in ("vol.block_size", "anchor.at256", "anchor.at_last", "anchor.at_last_256", "anchor.main_blocks",
                                               "map.order", "vat.form", "sparing.entries")}

    # ---- the driver
    def view_options(self, mount):
        return ["ro"] + [o for o in mount if o.split("=", 1)[0] in READ_OPTIONS]

    def entry_values(self, vm, path, kind, fd, guard):
        import fcntl
        out = {"udf:ea_size": None, "udf:ea_block": None, "udf:fibmap": None}
        if fd is None:
            return out
        n = guard("UDF_GETEASIZE", lambda: struct.unpack("<i", fcntl.ioctl(fd, UDF_GETEASIZE, bytes(4)))[0])
        out["udf:ea_size"] = n
        if n:
            buf = bytearray(max(n, 8))
            if guard("UDF_GETEABLOCK", lambda: fcntl.ioctl(fd, UDF_GETEABLOCK, buf, True)) is not None:
                out["udf:ea_block"] = bytes(buf[:n]).hex()
        if kind == "file":
            out["udf:fibmap"] = guard("FIBMAP", lambda: self.fibmap(vm, fd))
        return out

    def fibmap(self, vm, fd):
        import fcntl
        bs = mounted_block_size(vm)
        total = (os.fstat(fd).st_size + bs - 1) // bs
        runs = []
        for k in range(min(total, FIBMAP_MAX)):
            try:
                b = struct.unpack("<i", fcntl.ioctl(fd, FIBMAP, struct.pack("<i", k)))[0]
            except OSError as e:
                if e.errno == errno.ERANGE and k == 0:         # udf_bmap's -EINVAL as a block number: data in the ICB
                    return None
                raise
            if not b:
                continue
            if runs and runs[-1]["logical"] + runs[-1]["length"] == k and runs[-1]["physical"] + runs[-1]["length"] == b:
                runs[-1]["length"] += 1
            else:
                runs.append({"logical": k, "physical": b, "length": 1})
        return runs + ([{"not_read": total - FIBMAP_MAX}] if total > FIBMAP_MAX else [])

    def volume_values(self, vm):
        """The volume identifier the driver keeps (the primary volume descriptor's; it has no label or uuid ioctl)."""
        import fcntl
        fd = os.open(vm.MNT, os.O_RDONLY)
        try:
            raw = bytearray(32)
            fcntl.ioctl(fd, UDF_GETVOLIDENT, raw, True)
        finally:
            os.close(fd)
        ssz = int(Path(f"/sys/block/{vm.DEVNAME}/queue/logical_block_size").read_text())
        return {"label": bytes(raw).split(b"\0")[0].decode("utf-8", "replace") or None, "udf:device_block_size": ssz,
                "udf:write_allowed": "yes" if write_allowed(vm) else "no"}

    def read_tree(self, vm):
        """Every entry of the volume read: `(path, errors)` of the first the driver refuses, or None."""
        if not hasattr(self, "_bad"):
            self._bad = next(((x["path"], x["errors"]) for x in vm.walk() if x["errors"]), None)
        return self._bad

    def problems(self, vm):
        """The kernel lines so far that envlib.kernel_problems would report for the reader run."""
        lines = vm.kernel_log()
        start = next((i for i, x in enumerate(lines) if formats.KMSG_MARK in x), -1)
        return [x for x in lines[start + 1:] if re.search(self.KERNEL_PROBLEMS + "|" + ENGINE_PROBLEMS, x)]

    def read_case(self, vm, case):
        """rules.md section 3: a volume whose read-write open the driver refuses while the read-only one works is `read-only-only`
        (record-format section 7) for every case it holds; a problem in the kernel log stands beside it, in the observation's `also`.
        The case is everything in its folder, whatever the names. What goes wrong with it comes first, with `read-only-only` beside it where that holds too: a refused read is
        error-on-access. Then the reserve volume descriptor sequence: the driver falls back to it with at most the line that the main one
        has no primary volume descriptor (super.c udf_process_sequence), so the disk's bytes tell (tally_udf.Volume.used); or the mirror
        of the metadata file, which the driver names in the log. A case without
        a folder is a state of the volume: its read is that of the whole tree, since the engine would take the mount alone for one."""
        at = f"{vm.MNT}/cases/{self.case_folder(case, self.MOUNT_TYPE)}"
        folder = os.path.lexists(at)
        try:
            word = vm.read_subject(case) if folder else "error-on-access" if self.read_tree(vm) else "reads-as-valid"
        except OSError:
            word = "error-on-access"
        lines = self.problems(vm)                              # before the remount, which is no part of the reader's read
        if not hasattr(self, "_write"):
            self._write = write_allowed(vm)
        beside = [] if self._write else ["read-only-only"]
        if word != "reads-as-valid":
            return word, [x for x in beside if x != word]
        if not folder and os.path.lexists(f"{vm.MNT}/cases"):
            if self._write:                                    # the engine tells a lost folder from one the build never made
                raise FileNotFoundError(errno.ENOENT, "no folder", case)
            raise RuntimeError(f"{case} has no folder in /cases of a volume that opens read-only only: a lost folder or a state of the "
                               "volume? The design makes a folder for each of its cases")
        if all("Primary Volume Descriptor not found" in x for x in lines) and getattr(tu.Volume(tu.Disk(f"/dev/{vm.DEVNAME}")), "used", None) == "reserve":
            return "uses-redundant-copy", beside
        if any("trying to read from MIRROR" in x or ": metadata inode efe " in x for x in lines) and \
                all(re.search(r"trying to read from MIRROR|: metadata inode efe (not found|does not have short)|: udf_read_inode: \(ino", x) for x in lines):
            # partition.c udf_get_pblock_meta25, at a block's lookup; super.c udf_load_metadata_files, at the mount, behind the line of
            # inode.c on what is wrong with the entry: without the mirror's
            # entry too there is no mount, or no block
            return "uses-redundant-copy", beside
        return "read-only-only" if not self._write else word

    def content_steps(self, argv):
        """What the field editor does to a file as the driver shows it: a size, one more name. Bytes that it writes itself (data, ads) and names
        it changes by their place (fid-set) are not told by the command: the design's `content` says what those files hold."""
        if Path(argv[0]).name in ("$OPS", "ops.py") and argv[1:2] in (["truncate-write"], ["mmap-write"]):
            from contents import view_path
            path, size, off, (text, _, times) = view_path(argv[2]), int(argv[3], 0), int(argv[4], 0), argv[5].partition("*")
            data = bytes.fromhex(text) * int(times or 1)
            if len(set(data)) != 1:
                return []                                      # the design's `content` says it
            return [("byte", path, [(off, len(data))], data[0], f"the byte 0x{data[0]:02x}, repeated"), ("size", path, size)]
        at = next((i for i, w in enumerate(argv[:2]) if w == "$UDFEDIT" or w.endswith("udfedit.py")), None)
        c = argv[at + 2:] if at is not None else []
        if c[:1] == ["set"] and c[1].startswith("path:") and "icb.file_type=13" in c:   # a stream directory: no longer in the tree
            return [("remove", c[1][5:])]
        if c[:1] == ["set"] and c[1].startswith("path:"):
            return [("size", c[1][5:], int(w[5:], 0)) for w in c[2:] if re.fullmatch(r"size=(0x[0-9a-fA-F]+|\d+)", w)]
        if c[:1] == ["fid-add"] and c[3].startswith("8:") and c[4].startswith("/"):
            return [("link", c[4], c[1].rstrip("/") + "/" + c[3][2:])]
        return []

    # ---- dump, oracle, checker
    def plain_volumes(self):
        size = 12 << 20
        shapes = [(b, "hd", r, ()) for b in (512, 2048, 4096) for r in ("0x0102", "0x0150", "0x0200", "0x0201")] + [
            (2048, m, r, ()) for m in ("cdrw", "dvdrw", "cdr") for r in ("0x0150", "0x0201")] + [(2048, "bdr", r, ()) for r in ("0x0250", "0x0260")] + [
            (2048, "hd", "0x0201", (f"--space={x}",)) for x in ("freedbitmap", "freedtable", "unalloctable")] + [
            (2048, "hd", "0x0150", ("--strategy=4096",)), (2048, "hd", "0x0201", ("--ad=short",))]
        return [(["mkudffs", "--utf8", f"--media-type={m}", f"--udfrev={r}", f"--blocksize={b}", *more, *([f"--minblocks={size // b}"] if m in ("cdr", "bdr") else []), "$IMG"], size)
                for b, m, r, more in shapes]

    def dump(self, el, img, others, numbers, cmdfile):
        run = el.run_tool(info_argv(el, img.name, tu.facts(str(img))["volume"]), cwd=img.parent)
        text = "$ " + " ".join(["udfinfo", *run["argv"][1:]]) + "\n" + "\n".join(run["output"]) + "\n"
        if not "".join(run["output"]).strip() and run["exit"] >= 0:
            raise el.Fatal(f"udfinfo exit {run['exit']} and no output")
        return text + (f"# exit {run['exit']}\n" if run["exit"] else "")

    def unread_blocks(self, line, facts):
        return [(0, *x) for x in facts.get("udf:ad.unread") or []]     # the driver has no FIEMAP

    def oracle(self, lines, facts, volume):
        return compare(lines, facts, volume)

    def check(self, el, img, others, volume):
        """udfinfo (rules.md section 3): it repairs nothing. A non-zero exit comes only before the volume is read (udfinfo/main.c: no
        device, no recognition sequence, no anchor), a finding is a Warning or Error line with exit 0. Its `Note:` is not one."""
        run = el.run_tool(info_argv(el, img.name, volume), cwd=img.parent)
        run["argv"][0] = "udfinfo"
        state = verdict(el, run["exit"], run["output"])
        owners = set()
        if state == "report-only":                             # one run reads the whole volume: a finding is the word of the case that causes it
            slug, seen = re.sub(r"-img\d+\.\w+$", "", img.name), {}
            for x in FINDING_OF.read_text(encoding="utf-8").splitlines()[1:] if FINDING_OF.is_file() else []:
                f, case, line = x.split("\t")
                if f == slug:
                    seen.setdefault(line, set()).add(case)
            for x in run["output"]:
                if FINDING.match(x):
                    if x not in seen:
                        raise el.Fatal(f"whose is the checker's line {x!r}? Run make-designs.py try {slug}")
                    owners |= seen[x]
        design = FINDING_OF.parent / "designs" / (re.sub(r"-img\d+\.\w+$", "", img.name) + ".json")
        if design.is_file():
            blind = one_mistake(img, json.loads(design.read_text(encoding="utf-8")))
            if blind:
                raise el.Fatal("the image does not show what case-shows.tsv says, a reader with the mistake reads the same: " + ", ".join(blind))
        return {"runs": [run], "state": state, "repaired": False, "owners": owners}

    def case_state(self, case, checked):
        return "clean" if checked["state"] == "report-only" and case not in checked["owners"] else checked["state"]


FINDING = re.compile(r"udfinfo: (?:Warning|Error): ")
FINDING_OF = Path(__file__).resolve().parents[4] / "catalog" / "udf" / "checker-lines.tsv"     # whose: written by make-designs.py try


def one_mistake(img, design):
    """The cases of a design whose named mistake (case-shows.tsv, wrongreaders.py) changes nothing that is read, as texts"""
    if str(EDITOR.parent) not in sys.path:
        sys.path.append(str(EDITOR.parent))
    import wrongreaders                                       # here: the build VM has this file only
    return [f"{c} ({r})" for c, r in wrongreaders.same(img, {c for x in (design.get("source") or []) + design["steps"] for c in x.get("case") or []})[0]]


def verdict(el, code, output):
    if code < 0:                                               # a signal ended it
        return "abort"
    if code > 1:
        raise el.Fatal(f"udfinfo ended with {code}: no verdict of rules.md section 3 says what that means")
    if code:
        return "abort"
    return "report-only" if any(FINDING.match(x) for x in output) else "clean"


FORMAT = Udf()
