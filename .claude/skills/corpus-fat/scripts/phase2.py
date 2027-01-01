"""FAT's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): dosfstools, mtools and the kernel drivers
vfat and msdos, the field editor as a host step, the dump, the second oracle over the tally's facts, and fsck.fat's verdicts
(catalog/fat/rules.md section 3). The host's part and the build VM's; imported, not run. `linux:` sources are v7.3 fs/fat.
"""
import datetime
import json
import os
import re
import struct
import sys
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
EDITOR = HERE / "fatedit.py"
# include/uapi/linux/msdos_fs.h: _IOR('r', 0x10, __u32), _IOR('r', 0x13, __u32), _IOR('r', 1, struct __fat_dirent[2]) of 2 x 280 bytes
FAT_IOCTL_GET_ATTRIBUTES, FAT_IOCTL_GET_VOLUME_ID, VFAT_IOCTL_READDIR_BOTH = 0x80047210, 0x80047213, 0x82307201
ATTRS = {1: "ro", 2: "hidden", 4: "sys", 8: "volume", 16: "dir", 32: "arch"}
# the mount options that change what is read (rules.md section 3). A design that says nothing has DEFAULTS: names in UTF-8, times in UTC
READ_OPTIONS = ("codepage", "iocharset", "utf8", "shortname", "tz", "time_offset", "check", "dos1xfloppy", "usefree", "nocase", "dotsOK", "nonumtail",
                "uni_xlate", "rodir", "sys_immutable")
DEFAULTS = {"vfat": ("codepage=437", "iocharset=iso8859-1", "utf8", "shortname=mixed", "tz=UTC"), "msdos": ("codepage=437", "tz=UTC")}

# The registry text of the view's scoped keys (rules.md section 8): key -> (meaning, kind, encoding, source). Every key of the view comes from the
# driver; the disk's own values are the tally's facts (catalog/fat/facts.md).
REGISTRY = {
    "fat:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own, a system file is immutable with sys_immutable", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "fat:blocks": ("Entry: statx stx_blocks (inode.c fat_fill_inode: the size rounded up to clusters)", "number", "512-byte units", "reader"),
    "fat:blksize": ("Entry: statx stx_blksize (file.c fat_getattr: the cluster size)", "number", "bytes", "reader"),
    "fat:rdev": ("Entry: always null, FAT has no device nodes", "number", "[major, minor]", "reader"),
    "fat:attributes": ("Entry: ioctl FAT_IOCTL_GET_ATTRIBUTES (file.c fat_ioctl_get_attributes): the attribute byte's low six bits; the root has dir alone; pairs with the fact fat:entry.attr", "named", "list of ro, hidden, sys, volume, dir, arch", "reader"),
    "fat:short_name": ("Entry: the 8.3 name that ioctl VFAT_IOCTL_READDIR_BOTH gives for the entry in its folder's list (dir.c fat_ioctl_filldir), in the mount's character set and case; null for the root, on a mount as msdos, and where the folder cannot be listed; pairs with the facts fat:entry.short and fat:entry.name_hex", "text", "as the driver prints it; U+FFFD for bytes that are not UTF-8", "reader"),
    "fat:short_name_raw": ("Entry: the bytes of the key short_name, only when they are not valid UTF-8", "text", "hex", "reader"),
    "fat:volume_id": ("Volume: ioctl FAT_IOCTL_GET_VOLUME_ID (inode.c fat_fill_super: the serial number, whatever the signature before it says); pairs with the fact fat:boot.serial", "number", "u32", "reader"),
    **{f"fat:label_{t}{r}": (f"Volume: {'the bytes of the key label_' + t + ', only when they are not valid UTF-8' if r else 'the label that ' + how + ' shows of the mounted device, null when it says there is none; the driver shows none, so this is no word of the authority'}", "text", "hex" if r else "text, spaces at the end cut", "reader")
       for t, how in (("fatlabel", "`fatlabel` of dosfstools 4.2"), ("mlabel", "`mlabel -s` of mtools 4.0.50"), ("blkid", "`blkid -p` of the build system")) for r in ("", "_raw")},
    "fat:label_failed": ("Volume: which of the three label tools ended with an error (their label is null then); what a tool says beside the label is no part of it", "named", "list of fatlabel, mlabel, blkid", "reader"),
    "fat:statfs_bsize": ("Volume: statfs f_bsize (inode.c fat_statfs: the cluster size); pairs with the fact fat:layout.cluster_bytes", "number", "bytes", "reader"),
    "fat:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "fat:statfs_blocks": ("Volume: statfs f_blocks: the clusters the driver uses, no more than the FAT has entries for; pairs with the fact fat:layout.clusters", "number", "clusters", "reader"),
    "fat:statfs_bfree": ("Volume: statfs f_bfree: the free entries counted, or FSInfo's count on a mount with usefree; pairs with the facts fat:table.free and fat:info.free", "number", "clusters", "reader"),
    "fat:statfs_bavail": ("Volume: statfs f_bavail (f_bfree)", "number", "clusters", "reader"),
    "fat:statfs_files": ("Volume: statfs f_files, always 0", "number", "count", "reader"),
    "fat:statfs_ffree": ("Volume: statfs f_ffree, always 0", "number", "count", "reader"),
    "fat:statfs_namemax": ("Volume: statfs f_namemax (255 or 12 characters of 6 bytes)", "number", "bytes", "reader"),
    "fat:statfs_flags": ("Volume: statfs f_flag of the read-only view mount", "named", "list of ST_* names, lowercase", "reader"),
    "fat:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount (inode.c fat_show_options); vfat alone shows shortname", "named", "list of option words as the driver prints them", "reader"),
}


def options(mtype, mount):
    """A reader's options: the design's that change what is read, over the defaults. `utf8=0` takes the default utf8 away, as uni_xlate does; so does an
    iocharset of the design's own."""
    given = [o for o in mount if o.split("=", 1)[0] in READ_OPTIONS]
    names = {o.split("=", 1)[0] for o in given} | ({"utf8"} if any(o.startswith(("iocharset=", "uni_xlate")) for o in given) else set()) \
        | ({"tz"} if any(o.startswith("time_offset=") for o in given) else set())
    return [o for o in DEFAULTS[mtype or "vfat"] if o.split("=", 1)[0] not in names] + given


def iso(ns):
    """A time as the view writes it (vmjob.py iso)."""
    if ns is None:
        return None
    sec, nsec = divmod(ns, 10 ** 9)
    t = datetime.datetime(1970, 1, 1, tzinfo=datetime.timezone.utc) + datetime.timedelta(seconds=sec)
    return f"{t.year:04d}-{t.month:02d}-{t.day:02d}T{t.hour:02d}:{t.minute:02d}:{t.second:02d}.{nsec:09d}Z"


def shown(raw):
    return raw.decode("utf-8", "replace")


def compare(lines, facts, view):
    """The disagreements between the view and the tally's facts. `lines`: the view's entry lines; `view`: its volume record. The names an entry has under
    the mount's options come from fatread.py's reader, from the facts' bytes."""
    dis, vol = [], facts["volume"]

    def differ(path, fact, a, b):
        if a != b:
            dis.append({"path": path, "fact": fact, "view": a, "dump": b})

    if view.get("state") in ("refused", "hangs", "crashes"):
        return dis
    if str(HERE) not in sys.path:
        sys.path.append(str(HERE))
    from fatread import Reader
    opts = view.get("fat:mount_options") or []
    vfat = any(o.startswith("shortname=") for o in opts)
    r = Reader.names([*opts, *([] if vfat else ["msdos"])])
    v = lambda k: vol.get("fat:" + k)  # noqa: E731
    differ("/", "volume_id", view.get("fat:volume_id"), v("boot.serial"))
    differ("/", "cluster_size", view.get("fat:statfs_bsize"), v("layout.cluster_bytes"))
    differ("/", "clusters", view.get("fat:statfs_blocks"), v("layout.clusters") + min(0, v("layout.fat_spare")))
    trusted = "usefree" in opts and v("info.valid") and not v("info.free_unknown") and v("info.free") <= v("layout.clusters")
    differ("/", "free", view.get("fat:statfs_bfree"), v("info.free") if trusted else v("table.free"))
    below = {}
    for f in facts["objects"]:
        if f["path"] != "/":
            below.setdefault(f["path"].rsplit("/", 1)[0], []).append(f)
    by_path, cluster = {}, v("layout.cluster_bytes") or 1
    for x in lines:
        by_path.setdefault(x["path"], []).append(x)
    seen, todo = {"/"}, [("", "")]
    root = next((f for f in facts["objects"] if f["path"] == "/"), {})
    for x in by_path.get("/", []):
        if x.get("nlink") is not None:
            differ("/", "nlink", x["nlink"], root.get("fat:dir.dirs", 0) + 2)
        if x.get("size") is not None:
            differ("/", "size", x["size"], root["fat:chain.clusters"] * cluster if v("layout.fat_bits") == 32 else (v("bpb.root_entries") or 0) * 32)
    while todo:
        at, there = todo.pop()
        listing = by_path.get(there or "/", [{}])[0]
        if (listing.get("errors") or {}).keys() & {"lstat", "readdir"}:
            seen |= {p for p in by_path if p.startswith(there + "/")}
            continue
        entries = []
        for f in below.get(at, []):
            g = lambda k, d=0, f=f: f.get("fat:" + k, d)  # noqa: E731
            raw = bytes.fromhex(g("entry.name_hex"))
            if raw in (b".          ", b"..         "):
                continue
            name = f.get("fat:lfn.name") if vfat else None
            hexa = f.get("fat:lfn.name_hex")
            u = list(struct.unpack(f"<{len(hexa) // 4}H", bytes.fromhex(hexa))) if hexa else None if name is None and not (vfat and f.get("fat:lfn.valid")) else \
                [int.from_bytes(b, "little") for b in re.findall(rb"(?s)..", (name or "").encode("utf-16-le", "surrogatepass"))]
            e = raw + bytes([g("entry.attr"), g("entry.ntres")]) + bytes(19)
            short = r.short(e)
            if short or u is not None:
                entries.append({"raw": e, "short": short, "long": u, "fact": f})
        for n in dict.fromkeys(r.text(x) for x in entries):
            p = f"{there}/{shown(n)}"
            seen.add(p)
            if p not in by_path:
                dis.append({"path": p, "fact": "entry", "view": "not shown", "dump": "present"})
                continue
            hit = r.lookup(entries, n)
            for line in by_path[p]:
                if line.get("name_raw") and line["name_raw"] != n.hex():
                    continue
                if hit is None or line.get("mode_octal") is None:          # nothing opens by this name, or lstat failed: the errors say it
                    continue
                f = hit["fact"]
                g = lambda k, d=0, f=f: f.get("fat:" + k, d)  # noqa: E731
                differ(p, "type", line["type"], g("entry.type"))
                differ(p, "size", line["size"], g("chain.clusters") * cluster if g("entry.type") == "dir" else g("entry.size"))
                if g("entry.type") == "dir":
                    differ(p, "nlink", line["nlink"], g("dir.dirs") + 2)
                attrs = line.get("fat:attributes")
                if attrs is not None:
                    differ(p, "attributes", attrs, [t for b, t in ATTRS.items() if g("entry.attr") & b])
                m = r.time(g("entry.time"), g("entry.date"))
                differ(p, "mtime", line["mtime"], iso(m))
                differ(p, "atime", line["atime"], iso(r.time(0, g("entry.adate")) if vfat else m // (86400 * 10 ** 9) * 86400 * 10 ** 9))
                if vfat:
                    differ(p, "btime", line.get("btime"), iso(r.time(g("entry.ctime"), g("entry.cdate"), g("entry.ctime_cs"))))
                    if line.get("fat:short_name") is not None:
                        differ(p, "short_name", line.get("fat:short_name_raw") or line["fat:short_name"].encode("utf-8").hex(), hit["short"].hex())
                if g("entry.type") == "dir":
                    todo.append((f["path"], p))
    for p in by_path:
        if p not in seen:
            dis.append({"path": p, "fact": "entry", "view": "present", "dump": "no entry of this name"})
    return dis


class Fat(formats.Format):
    PACKAGES = ("dosfstools", "mtools")
    CONTENT_STREAM = 2
    MOUNT_TYPE = "vfat"
    READER_OPTIONS = ("ro",)         # rules.md section 3: `mount -t vfat -o ro`
    ENTRY_VALUES = ("statx",)        # the driver has no FS_IOC_GETFLAGS, GETVERSION, FSGETXATTR or FIEMAP
    OBJECT_NUMBERS = False           # st_ino counts the inodes of the mount
    CASE_FOLDERS = False             # many cases are a state of the volume or an entry of the root
    HOST_TOOLS = ("mkfs.fat", "fatlabel", "fsck.fat", "mcopy", "mmd", "mmove", "mren", "mdel", "mdeltree", "mrd", "mattrib", "mlabel", "mformat")
    # misc.c _fat_msg: `FAT-fs (vda): ...`; not the notes that a mount failed (inode.c: the word `refuses` says it) or that an I/O charset is not advised
    KERNEL_PROBLEMS = r"FAT-fs \([^)]*\): (?!utf8 is not a recommended|Can't find a valid|This doesn't look like a DOS 1\.x)"
    REGISTRY = REGISTRY

    def tool_env(self, prefixes):
        # mtools: no configuration but ours, no question, a volume of any geometry; names in UTF-8
        return {"TZ": "UTC", "LC_ALL": "C.UTF-8", "MTOOLS_SKIP_CHECK": "1", "MTOOLSRC": "/dev/null"}

    def writer_env(self, prefixes):
        return {"LC_ALL": "C.UTF-8", "MTOOLS_SKIP_CHECK": "1"}

    # ---- steps
    def host_argv(self, el, argv, step, img):
        """`$FATEDIT $IMG COMMAND ...`: the field editor (scripts/fatedit.py) on the unmounted image."""
        if argv[0] != "$FATEDIT":
            return None
        if len(argv) < 3 or argv[1] != str(img):
            raise el.Fatal(f"host step $FATEDIT: `$FATEDIT $IMG COMMAND ...`: {' '.join(argv)[:120]}")
        return ["python3", str(EDITOR), *argv[1:]]

    def content_steps(self, argv):
        """What `$OPS append` writes: SIZE bytes of the generator to each file in turn, TIMES times; the other commands of ops.py write no data."""
        if Path(argv[0]).name not in ("$OPS", "ops.py") or "append" not in argv:
            return []
        from contents import view_path
        a = list(argv[1:])
        val = {}
        for o in ("--seed", "--root", "--stream"):
            if o in a:
                n = a.index(o)
                val[o] = a[n + 1]
                del a[n:n + 2]
        times, size = int(a[1]), int(a[2])
        return [("write", view_path(f), [(0, times * size)], {"stream": 2, "seed": val["--seed"], "identity": view_path(f)}) for f in a[3:]]

    # ---- the driver
    def case_folder(self, case, mtype):
        """msdos has names of 8 characters: the class's first letter, the area and the number. The folders of the built disks have older names, of
        the area and the number alone, `i` before one of a broken form (catalog/fat/names.tsv)."""
        if mtype != "msdos":
            return case
        m = re.fullmatch(r"[A-Z0-9]+-(?:(INV|VAL|DMG|GRD|CHK)-)?([A-Z0-9]+)-(\d+)", case)
        return ((m[1][0] + m[2][:4] if m[1] else m[2][:5]) + m[3]).lower() if m else case

    def view_options(self, mount):
        return ["ro", *options(self.mtype_of(mount), mount)]

    @staticmethod
    def mtype_of(mount):
        """The hook has no mount type: a design for msdos names an option of that driver alone or `quiet`, which changes no read."""
        return "msdos" if any(o.split("=", 1)[0] in ("nocase", "dotsOK", "quiet") for o in mount) else "vfat"

    def entry_values(self, vm, path, kind, fd, guard):
        import fcntl
        out = {"fat:attributes": None, "fat:short_name": None}
        if fd is not None:
            a = guard("FAT_IOCTL_GET_ATTRIBUTES", lambda: struct.unpack("<I", fcntl.ioctl(fd, FAT_IOCTL_GET_ATTRIBUTES, bytes(4)))[0])
            if a is not None:
                out["fat:attributes"] = [n for b, n in ATTRS.items() if a & b] + ([f"unknown_0x{a & ~0x3F:x}"] if a & ~0x3F else [])
        if vm.MTYPE == "vfat" and path != os.fsencode(vm.MNT):
            folder, name = os.path.split(path)
            if getattr(self, "names_of", None) != folder:      # one folder's list at a time: the walk goes through a folder in one piece, or asks again
                self.names_of, self.names = folder, self.both(folder)
            short = self.names.get(name)
            if short is not None:
                out["fat:short_name"], raw = vm.text_raw(short)
                if raw:
                    out["fat:short_name_raw"] = raw
        return out

    @staticmethod
    def both(folder):
        import fcntl
        """{listed name: short name} of a folder, the first of each name; {} when the driver refuses to list it."""
        out = {}
        try:
            fd = os.open(folder, os.O_RDONLY | os.O_DIRECTORY)
        except OSError:
            return out
        try:
            for _ in range(1 << 17):
                b = fcntl.ioctl(fd, VFAT_IOCTL_READDIR_BOTH, bytes(560))
                if not struct.unpack_from("<H", b, 16)[0]:
                    break
                short, long = b[18:274].split(b"\0")[0], b[298:554].split(b"\0")[0]
                out.setdefault(long or short, short)
        except OSError:
            pass
        finally:
            os.close(fd)
        return out

    def volume_values(self, vm):
        import fcntl
        fd = os.open(vm.MNT, os.O_RDONLY)
        try:
            out = {"fat:volume_id": struct.unpack("<I", fcntl.ioctl(fd, FAT_IOCTL_GET_VOLUME_ID, bytes(4)))[0]}
        finally:
            os.close(fd)
        if str(HERE) not in sys.path:
            sys.path.append(str(HERE))
        import labels
        major, minor = os.major(os.stat(vm.MNT).st_dev), os.minor(os.stat(vm.MNT).st_dev)
        said, failed = labels.shown("/dev/" + os.path.basename(os.path.realpath(f"/sys/dev/block/{major}:{minor}")))
        for tool, raw in said.items():
            out[f"fat:label_{tool}"], hexa = vm.text_raw(raw) if raw is not None else (None, None)
            if hexa:
                out[f"fat:label_{tool}_raw"] = hexa
        out["fat:label_failed"] = failed
        return out

    def read_case(self, vm, case):
        """rules.md section 3: everything in the case's folder, or, for a case without one (a state of the volume, an entry of the root), the whole tree."""
        if any(os.path.lexists(f"{vm.MNT}/cases/{n}") for n in vm.FOLDERS.get(case) or [self.case_folder(case, vm.MTYPE)]):
            return vm.read_subject(case)
        return "error-on-access" if vm.read_objects([vm.MNT]) else "reads-as-valid"

    def case_lines(self, lines, case, folder):
        """A case without a folder is the whole view."""
        return super().case_lines(lines, case, folder) or lines

    # ---- dump, oracle, checker
    def dump(self, el, img, others, numbers, cmdfile):
        """`fsck.fat -n -v` (the boot sector's values) and `mdir -/ -a -f`: a tool that refuses the volume says so in the dump, one that crashes too. And, there
        being no hook of its own for it: the design's named mistakes must read this image differently (wrongreaders.py)."""
        parts = []
        for argv in ([el.tool("fsck.fat"), "-n", "-v", img.name], [el.tool("mdir"), "-/", "-a", "-f", "-i", img.name, "::"]):
            r = el.run_tool(argv, cwd=img.parent)
            text = "\n".join(r["output"])
            parts.append("$ " + " ".join([Path(argv[0]).name, *argv[1:]]) + "\n" + text + "\n" + (f"# exit {r['exit']}\n" if r["exit"] else "")
                         + (f"# ended: {r['ended']}\n" if r.get("ended") else ""))
        design = el.CATALOG / "designs" / (re.sub(r"-img\d+\.\w+$", "", img.name) + ".json")
        if design.is_file():
            if str(HERE) not in sys.path:
                sys.path.append(str(HERE))
            import wrongreaders
            blind = wrongreaders.blind(img, json.loads(design.read_text(encoding="utf-8")))
            if blind:
                raise el.Fatal("the image does not show what case-shows.tsv says: " + "; ".join(blind))
        return "".join(parts)

    def dump_paths(self, text):
        """The entries that `mdir -/ -a -f` lists, by the long name where there is one, else by the short one."""
        out, folder = set(), None
        for x in text.splitlines():
            if x.startswith("$ "):
                folder = None
            elif m := re.fullmatch(r"Directory for ::(/.*)", x):
                folder = m[1].rstrip("/")
            elif folder is not None and (m := re.fullmatch(r"(.{8}) (.{3}) +(?:<DIR>|\d+) +\d{4}-\d\d-\d\d +\d+:\d\d ?(?: (.+))?", x)):
                name = m[3] or m[1].rstrip() + ("." + m[2].rstrip() if m[2].strip() else "")
                if name not in (".", ".."):
                    out.add(f"{folder}/{name}")
        return out

    def unread_blocks(self, line, facts):
        return []                                              # what lies behind a file's size is exposes.py's `stale`, said by the design

    def oracle(self, lines, facts, volume):
        return compare(lines, facts, volume)

    def check(self, el, img, others, volume):
        """`fsck.fat -a`, then `fsck.fat -n` on its result: exit 1 means fixed, a problem left and an abort alike, so the output says which."""
        runs = [el.run_tool([el.tool("fsck.fat"), "-a", str(img)], shown=["fsck.fat", "-a", img.name])]
        text, code = "\n".join(runs[0]["output"]), runs[0]["exit"]
        wrote = "Filesystem was changed" in text or "Writing changes." in text
        if runs[0].get("ended"):
            return {"runs": runs, "state": "abort", "repaired": wrote}
        if code == 0:
            return {"runs": runs, "state": "clean", "repaired": False}
        if code != 1 or not wrote and "Filesystem was changed" not in text:
            left = code == 1 and re.search(r"^\S.*: \d+ files, \d+/\d+ clusters$", text, re.M)   # the last line of a run that came to its end
            if not left:
                return {"runs": runs, "state": "abort", "repaired": wrote}
        runs.append(el.run_tool([el.tool("fsck.fat"), "-n", str(img)], shown=["fsck.fat", "-n", img.name]))
        return {"runs": runs, "state": "fixed" if runs[1]["exit"] == 0 else "report-only", "repaired": wrote}

    def plain_volumes(self):
        """Every type, cluster size and sector size that the two format tools write, with a small tree."""
        tree = " && printf 'x%.0s' $(seq 1 3000) > $0.a && mmd -i $0 ::/Folder '::/A long folder name' && mcopy -i $0 $0.a '::/A long file name.text' && mcopy -i $0 $0.a ::/Folder/B.TXT && rm $0.a"
        made = [(f"mkfs.fat --invariant {o} $0 > $0.log", k) for o, k in (
            ("-F 12", 1440), ("-F 12", 720), ("-F 12 -s 8", 8192), ("-F 12 -S 1024", 1440), ("-F 16", 16384), ("-F 16 -s 4", 32768), ("-F 16 -r 1024", 16384), ("-F 16 -S 2048 -s 1", 16384),
            ("-F 32 -s 1", 40960), ("-F 32", 262144), ("-F 32 -s 2 -f 1", 81920), ("-F 32 -b 0", 40960))]
        made += [(f"mformat -i $0 {o} ::", k) for o, k in (("-f 1440", 1440), ("-f 360", 360), ("-f 2880", 2880), ("-F -c 1 -T 81920", 40960), ("-T 65536 -c 4", 32768))]
        return [(["sh", "-c", c + tree, "$IMG"], k << 10) for c, k in made]

    def other_readers(self, el, img, others):
        """mtools, not graded: the whole volume unpacked beside the copy, and its label."""
        return [[el.tool("mlabel"), "-s", "-i", img.name, "::"], [el.tool("mdir"), "-/", "-b", "-a", "-i", img.name, "::"]]


FORMAT = Fat()
