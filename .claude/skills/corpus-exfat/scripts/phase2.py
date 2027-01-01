"""exFAT's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): exfatprogs, relan's exfat and the kernel driver,
the field editor as a host step, the dump, the second oracle over the tally's facts, and fsck.exfat's verdicts (catalog/exfat/rules.md section 3).
The host's part and the build VM's; imported, not run. `linux:` sources are v7.3 fs/exfat."""
import datetime
import errno
import os
import re
import struct
import sys
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
EDITOR, UPCASE = HERE / "exfatedit.py", HERE / "upcase"
FAT_IOCTL_GET_ATTRIBUTES = 0x80047210                          # linux:include/uapi/linux/msdos_fs.h
ATTRS = {1: "ro", 2: "hidden", 4: "sys", 8: "volume", 16: "dir", 32: "arch"}
READ_OPTIONS = ("iocharset", "utf8", "time_offset", "keep_last_dots", "errors", "sys_tz")       # the mount options that change what is read
DEFAULTS = ("iocharset=utf8",)

REGISTRY = {
    "exfat:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "exfat:blocks": ("Entry: statx stx_blocks (inode.c exfat_fill_inode: the size rounded up to clusters)", "number", "512-byte units", "reader"),
    "exfat:blksize": ("Entry: statx stx_blksize (file.c exfat_getattr: the cluster size)", "number", "bytes", "reader"),
    "exfat:rdev": ("Entry: always null, exFAT has no device nodes", "number", "[major, minor]", "reader"),
    "exfat:attributes": ("Entry: ioctl FAT_IOCTL_GET_ATTRIBUTES (file.c exfat_ioctl_get_attributes): the attributes the driver keeps; a directory never shows ro; pairs with the fact exfat:entry.attr", "named", "list of ro, hidden, sys, volume (the reserved bit 3), dir, arch", "reader"),
    "exfat:other_case_opens": ("Entry: what opens by the name with the case of each letter turned round (one character for one): `itself`, `another` object, or the error; null for a name without such letters and for the root. It shows the up-case table in use", "named", "itself, another or an errno name", "reader"),
    "exfat:label_error": ("Volume: the error that ioctl FS_IOC_GETFSLABEL ends with (dir.c exfat_read_volume_label), only when it does", "named", "errno name", "reader"),
    "exfat:statfs_bsize": ("Volume: statfs f_bsize (super.c exfat_statfs: the cluster size); pairs with the fact exfat:layout.cluster_bytes", "number", "bytes", "reader"),
    "exfat:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "exfat:statfs_blocks": ("Volume: statfs f_blocks: ClusterCount; pairs with the fact exfat:boot.clusters", "number", "clusters", "reader"),
    "exfat:statfs_bfree": ("Volume: statfs f_bfree: ClusterCount less the bits set in the bitmap (balloc.c exfat_count_used_clusters); pairs with the fact exfat:bitmap.free", "number", "clusters", "reader"),
    "exfat:statfs_bavail": ("Volume: statfs f_bavail (f_bfree)", "number", "clusters", "reader"),
    "exfat:statfs_files": ("Volume: statfs f_files, always 0", "number", "count", "reader"),
    "exfat:statfs_ffree": ("Volume: statfs f_ffree, always 0", "number", "count", "reader"),
    "exfat:statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "exfat:statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "exfat:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount (super.c exfat_show_options)", "named", "list of option words as the driver prints them", "reader"),
}


def iso(ns):
    """A time as the view writes it (vmjob.py iso)."""
    sec, nsec = divmod(ns, 10 ** 9)
    t = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=sec)
    return f"{t.year:04d}-{t.month:02d}-{t.day:02d}T{t.hour:02d}:{t.minute:02d}:{t.second:02d}.{nsec:09d}Z"


def attributes(attr):
    """The words of the key exfat:attributes for stored FileAttributes: the driver keeps no read-only bit of a directory, and none above bit 5."""
    return [n for b, n in ATTRS.items() if attr & b and not (b == 1 and attr & 16)]


def other_case(name):
    """The name with each letter's case turned round where that is one character of the same length; the name itself when it has none."""
    return "".join(c.swapcase() if len(c.swapcase()) == 1 and len(c.swapcase().encode("utf-16-le", "surrogatepass")) == len(c.encode("utf-16-le", "surrogatepass")) else c for c in name)


def compare(lines, facts, view):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `view`: its volume record."""
    dis, vol = [], facts["volume"]
    if view.get("state") in ("refused", "hangs", "crashes"):
        return dis
    if str(HERE) not in sys.path:
        sys.path.append(str(HERE))
    from exfatread import moment

    def differ(path, fact, a, b):
        if a != b:
            dis.append({"path": path, "fact": fact, "view": a, "dump": b})

    v = lambda k: vol.get("exfat:" + k)  # noqa: E731
    differ("/", "cluster_size", view.get("exfat:statfs_bsize"), v("layout.cluster_bytes"))
    differ("/", "clusters", view.get("exfat:statfs_blocks"), v("boot.clusters"))
    differ("/", "free", view.get("exfat:statfs_bfree"), v("bitmap.free"))
    if not view.get("exfat:label_error") and "label_raw" not in view:
        differ("/", "label", view.get("label") or "", v("label.text") or "")
    by_path = {}
    for x in lines:
        by_path.setdefault(x["path"], []).append(x)
    unread = [p.rstrip("/") + "/" for p, xs in by_path.items() if any((x.get("errors") or {}).keys() & {"lstat", "readdir"} for x in xs)]
    seen = {"/"}
    for f in facts["objects"]:
        g = lambda k, d=None, f=f: f.get("exfat:" + k, d)  # noqa: E731
        p = f["path"]
        if p == "/" or g("set.fault") or any(p.startswith(u) for u in unread):
            continue
        seen.add(p)
        if p not in by_path:
            dis.append({"path": p, "fact": "entry", "view": "not shown", "dump": "present"})
            continue
        for x in by_path[p]:
            if x.get("mode_octal") is None:                    # lstat failed: the errors say it
                continue
            differ(p, "type", x["type"], g("entry.type"))
            differ(p, "size", x["size"], g("stream.size", 0))
            a = x.get("exfat:attributes")
            if a is not None:
                differ(p, "attributes", a, attributes(g("entry.attr")))
            differ(p, "mtime", x["mtime"], iso(moment(g("time.modified"), g("time.modified_cs"), g("time.modified_zone"))))
            differ(p, "btime", x.get("btime"), iso(moment(g("time.created"), g("time.created_cs"), g("time.created_zone"))))
            differ(p, "atime", x["atime"], iso(moment(g("time.accessed"), 0, g("time.accessed_zone"))))
    for p in by_path:
        if p not in seen and not any(p.startswith(u) for u in unread):
            dis.append({"path": p, "fact": "entry", "view": "present", "dump": "no entry of this name"})
    return dis


class ExFat(formats.Format):
    PACKAGES = ("exfatprogs", "exfat")
    READERS = {"dumpexfat": {"reader": "exfat"}}     # relan's program, of its package
    CONTENT_STREAM = 2
    READER_OPTIONS = ("ro",)         # rules.md section 3
    ENTRY_VALUES = ("statx",)        # the driver has no FS_IOC_GETFLAGS, GETVERSION, FSGETXATTR or FIEMAP
    OBJECT_NUMBERS = False           # st_ino counts the inodes of the mount
    CASE_FOLDERS = False             # many cases are a state of the volume or an entry of the root
    HOST_TOOLS = ("tune.exfat", "exfatattrib")
    # `exFAT-fs (vda): ...`; not the notes that a mount failed (the word `refuses` says it)
    KERNEL_PROBLEMS = r"exFAT-fs \([^)]*\): (?!failed to recognize exfat type|mounted filesystem)"
    REGISTRY = REGISTRY

    def tool_env(self, prefixes):
        return {"TZ": "UTC", "LC_ALL": "C.UTF-8"}

    def writer_env(self, prefixes):
        return {"LC_ALL": "C.UTF-8"}

    def format_argv(self, tool, args):
        """`$UPCASE/<name>.bin` in --upcase is a table of scripts/upcase (make-upcase.py)."""
        return super().format_argv(tool, [a.replace("$UPCASE", str(UPCASE)) if isinstance(a, str) else a for a in args])

    # ---- steps
    def host_argv(self, el, argv, step, img):
        """`$EXFATEDIT $IMG EDIT ...`: the field editor (scripts/exfatedit.py) on the unmounted image."""
        if argv[0] != "$EXFATEDIT":
            return None
        if len(argv) < 3 or argv[1] != str(img):
            raise el.Fatal(f"host step $EXFATEDIT: `$EXFATEDIT $IMG EDIT ...`: {' '.join(argv)[:120]}")
        return ["python3", str(EDITOR), *argv[1:]]

    def content_steps(self, argv):
        """What `$OPS append` writes: SIZE bytes of the generator to each file in turn, TIMES times; the other commands of ops.py write no data."""
        if Path(argv[0]).name not in ("$OPS", "ops.py") or "append" not in argv:
            return []
        from contents import view_path
        a, val = list(argv[1:]), {}
        for o in ("--seed", "--root", "--stream"):
            if o in a:
                n = a.index(o)
                val[o] = a[n + 1]
                del a[n:n + 2]
        times, size = int(a[1]), int(a[2])
        return [("write", view_path(f), [(0, times * size)], {"stream": 2, "seed": val["--seed"], "identity": view_path(f)}) for f in a[3:]]

    # ---- the driver
    def view_options(self, mount):
        given = [o for o in mount if o.split("=", 1)[0] in READ_OPTIONS]
        names = {o.split("=", 1)[0] for o in given}
        return ["ro", *(o for o in DEFAULTS if o.split("=", 1)[0] not in names), *given]

    def entry_values(self, vm, path, kind, fd, guard):
        import fcntl
        out = {"exfat:attributes": None, "exfat:other_case_opens": None}
        if fd is not None:
            a = guard("FAT_IOCTL_GET_ATTRIBUTES", lambda: struct.unpack("<I", fcntl.ioctl(fd, FAT_IOCTL_GET_ATTRIBUTES, bytes(4)))[0])
            if a is not None:
                out["exfat:attributes"] = [n for b, n in ATTRS.items() if a & b] + ([f"unknown_0x{a & ~0x3F:x}"] if a & ~0x3F else [])
        if path != os.fsencode(vm.MNT):
            folder, name = os.path.split(path)
            try:
                turned = other_case(name.decode("utf-8")).encode("utf-8")
            except UnicodeDecodeError:
                return out
            if turned != name:
                try:
                    a = os.lstat(folder + b"/" + turned)
                    b = os.lstat(path)
                    out["exfat:other_case_opens"] = "itself" if a.st_ino == b.st_ino else "another"
                except OSError as e:
                    out["exfat:other_case_opens"] = errno.errorcode.get(e.errno, str(e.errno))
        return out

    def read_case(self, vm, case):
        """rules.md section 3: everything in the case's folder, or, for a case without one (a state of the volume, an entry of the root), the whole tree."""
        if os.path.lexists(f"{vm.MNT}/cases/{case}"):
            return vm.read_subject(case)
        return "error-on-access" if vm.read_objects([vm.MNT]) else "reads-as-valid"

    def case_lines(self, lines, case, folder):
        """A case without a folder is the whole view."""
        return super().case_lines(lines, case, folder) or lines

    def view(self, vm, seed):
        """The root's times are null: the volume stores none, and the driver gives those of the mount's clock (super.c exfat_read_root)."""
        lines, volume = super().view(vm, seed)
        for x in lines:
            if x["path"] == "/":
                x.update(dict.fromkeys(("mtime", "atime", "ctime", "btime")))
        return lines, volume

    # ---- dump, oracle, checker
    def dump(self, el, img, others, numbers, cmdfile):
        """dump.exfat: the boot sector's values and the space in use. A tool that
        refuses the volume says so in the dump."""
        r = el.run_tool([el.tool("dump.exfat"), img.name], cwd=img.parent)
        return f"$ dump.exfat {img.name}\n" + "\n".join(r["output"]) + "\n" + (f"# exit {r['exit']}\n" if r["exit"] else "") + (f"# ended: {r['ended']}\n" if r.get("ended") else "")

    def unread_blocks(self, line, facts):
        """What lies behind ValidDataLength is the fact stream.stale, which the case rules ask for."""
        return []

    def oracle(self, lines, facts, volume):
        return compare(lines, facts, volume)

    def check(self, el, img, others, volume):
        """`fsck.exfat -y`: 0 clean, 1 fixed, 4 a problem left, anything else or a signal: it gave up."""
        r = el.run_tool([el.tool("fsck.exfat"), "-y", str(img)], shown=["fsck.exfat", "-y", img.name])
        state = "abort" if r.get("ended") else {0: "clean", 1: "fixed", 4: "report-only"}.get(r["exit"], "abort")
        return {"runs": [r], "state": state, "repaired": r["exit"] == 1 and not r.get("ended")}

    def plain_volumes(self):
        """The cluster and sector sizes that the two format tools write."""
        made = [(f"mkfs.exfat -q {o} $0", k) for o, k in (("-c 512", 16), ("-c 4096", 16), ("", 64), ("-s 4096", 64), ("-c 128K", 64), ("-b 4096 -c 4096", 1))] + [("mkexfatfs $0", 16), ("mkexfatfs -s 1 $0", 16)]
        return [(["sh", "-c", c + " >/dev/null", "$IMG"], k << 20) for c, k in made]

    def other_readers(self, el, img, others):
        """relan's dump tool, not graded. His exfatfsck is left out: it never ends on a folder that holds itself, and takes all memory."""
        return [[el.tool("dumpexfat"), img.name]]


FORMAT = ExFat()
