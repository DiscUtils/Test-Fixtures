"""ISO 9660's part of the Phase 2 engine (tools/corpus/phase2/formats.py says what each name is for): the writers' packages, the kernel driver, the editor as a
host step, the names of a plain tree, the boot entries, the second oracle over the tally's facts (catalog/iso9660/rules.md sections 3 and 7). The format has no
checker. The host's part and the build VM's; imported, not run. `linux:` sources are v7.3 fs/isofs.
"""
import hashlib
import os
import re
import sys
from pathlib import Path

import formats

HERE = Path(__file__).resolve().parent
READ_OPTIONS = ("norock", "nojoliet", "sbsector", "session", "hide", "showassoc", "cruft", "block", "blocksize", "unhide")
NAMES = ("map=off", "check=strict", "iocharset=utf8")          # the recorded characters, in their case
PLATFORMS = {0: "x86", 1: "ppc", 2: "mac", 0xEF: "efi"}
MEDIA = {0: "none", 1: "floppy-1.2", 2: "floppy-1.44", 3: "floppy-2.88", 4: "hard-disk"}

REGISTRY = {
    "iso9660:statx_attributes": ("Entry: statx stx_attributes (masked by stx_attributes_mask); the driver sets none of its own", "named", "list of STATX_ATTR_* names, lowercase", "reader"),
    "iso9660:blocks": ("Entry: statx stx_blocks (inode.c isofs_read_inode: the size in units of 512 bytes)", "number", "512-byte units", "reader"),
    "iso9660:blksize": ("Entry: statx stx_blksize", "number", "bytes", "reader"),
    "iso9660:rdev": ("Entry: statx rdev major and minor, for a device node, null otherwise; pairs with the fact iso9660:entry.device", "number", "[major, minor]", "reader"),
    "iso9660:statfs_bsize": ("Volume: statfs f_bsize; pairs with the fact iso9660:pvd.block", "number", "bytes", "reader"),
    "iso9660:statfs_frsize": ("Volume: statfs f_frsize", "number", "bytes", "reader"),
    "iso9660:statfs_blocks": ("Volume: statfs f_blocks (the volume space size); pairs with the fact iso9660:pvd.blocks", "number", "blocks", "reader"),
    "iso9660:statfs_bfree": ("Volume: statfs f_bfree (always 0)", "number", "blocks", "reader"),
    "iso9660:statfs_bavail": ("Volume: statfs f_bavail (always 0)", "number", "blocks", "reader"),
    "iso9660:statfs_files": ("Volume: statfs f_files", "number", "count", "reader"),
    "iso9660:statfs_ffree": ("Volume: statfs f_ffree (always 0)", "number", "count", "reader"),
    "iso9660:statfs_namemax": ("Volume: statfs f_namemax", "number", "bytes", "reader"),
    "iso9660:statfs_flags": ("Volume: statfs f_flag of the view mount", "named", "list of ST_* names, lowercase", "reader"),
    "iso9660:tree": ("Volume: the tree that the driver lists, told by the options it shows and the trees of the disc; pairs with the fact iso9660:tree.shown", "named", "plain, rock-ridge, joliet", "reader"),
    "iso9660:mount_options": ("Volume: the superblock options /proc/self/mountinfo shows for the view mount (inode.c isofs_show_options)", "named", "list of option words as the driver prints them", "reader"),
}


def tree_of(d, shown, asked):
    """The tree that the driver lists (linux:inode.c isofs_show_options): it shows nojoliet while it reads the primary tree with Rock Ridge allowed, and norock when it left
    that for Joliet or was asked to."""
    if "nojoliet" in shown:
        return "rock-ridge" if d.trees["plain"].rr else "plain"
    return "joliet" if "joliet" in d.trees and "nojoliet" not in asked else "plain"


def plain_name(path):
    """rules.md section 7: without a final ;1, then without a final dot."""
    head, _, last = path.rpartition("/")
    return f"{head}/{re.sub(r'[.]$', '', re.sub(r';1$', '', last))}"


def compare(lines, facts, view):
    """The disagreements between the view and the tally's facts of the tree that the driver lists."""
    dis, vol = [], facts["volume"]

    def differ(path, fact, a, b):
        if a != b:
            dis.append({"path": path, "fact": fact, "view": a, "dump": b})
    if view.get("state") in ("refused", "hangs", "crashes"):
        return dis
    kind, ours = view.get("iso9660:tree"), vol.get("iso9660:tree.shown")
    if kind not in (vol.get("iso9660:tree.names") or []):
        dis.append({"path": "/", "fact": "tree", "view": kind, "dump": vol.get("iso9660:tree.names")})
        return dis
    differ("/", "blocks", view.get("iso9660:statfs_blocks"), vol.get("iso9660:pvd.blocks"))
    lead, by_path = "" if kind == ours else f"/{kind}:", {}
    if kind == "plain" and vol.get("iso9660:tree.rr"):         # the primary tree without its Rock Ridge: the facts have it with
        return dis
    for f in facts["objects"]:
        if f.get("iso9660:entry.tree") == kind and not f.get("iso9660:rec.assoc"):
            p = f["path"][len(lead):]
            by_path.setdefault(p.rstrip("~") if f.get("iso9660:name.shown_twin") else p, []).append(f)
    seen = set()
    for x in lines:
        p, errors = x["path"], x.get("errors") or {}
        same = [f for f in by_path.get(p, []) if id(f) not in seen]   # two objects may be shown with one name: the one of this type first
        f = next((f for f in same if f.get("iso9660:entry.type") == x.get("type")), same[0] if same else None)
        seen.add(id(f))
        if f is None:
            dis.append({"path": p, "fact": "entry", "view": "present", "dump": "no object of this path"})
            continue
        if x.get("type") is None or x.get("mtime") is None:
            continue
        g = lambda k: f.get("iso9660:" + k)  # noqa: E731
        differ(p, "type", x["type"], g("entry.type"))
        if g("entry.mtime"):
            whole, _, part = g("entry.mtime").partition(".")
            differ(p, "mtime", x["mtime"], f"{whole}.{part:0<9}Z")
        if x["type"] == "file":
            differ(p, "size", x["size"], g("entry.size"))
        if kind == "rock-ridge" and g("px.mode") is not None:
            differ(p, "mode", int(x["mode_octal"], 8) & 0o7777, int(g("px.mode"), 8) & 0o7777)
            for who in ("uid", "gid"):
                differ(p, who, x["owner"][who], g("px." + who))
            differ(p, "nlink", x["nlink"], g("px.links"))
        if x["type"] in ("chardev", "blockdev"):
            differ(p, "rdev", x["iso9660:rdev"], g("entry.device"))
        if x["type"] == "symlink" and "readlink" not in errors:
            differ(p, "target", x.get("target"), g("entry.target"))
    for p, f in ((p, f) for p, fs in by_path.items() for f in fs):
        if id(f) not in seen and not f.get("iso9660:dir.re"):
            dis.append({"path": p, "fact": "entry", "view": "not shown", "dump": "present"})
    return dis


class Iso9660(formats.Format):
    PACKAGES = ("libisoburn", "schilytools", "libarchive")
    TOOL_ROWS = ("genisoimage", "makefs")
    READERS = {"bsdtar": {"reader": "bsdtar", "version": "3.8.12"}}  # observations record the version as libarchive's
    TAGS = {"libisoburn": "{}", "schilytools": "{}", "genisoimage": "{}", "makefs": "{}"}
    HOST_TOOLS = ("xorriso", "mkisofs", "genisoimage")         # a later session
    CONTENT_STREAM = 2
    READ_ONLY = True
    FORMAT_ENV_NAMES = ("TZ",)
    CASE_FOLDERS = False                                       # a case's folder lies in the root, by the ID without prefix and dash (tally_iso9660.folder_of)
    OBJECT_NUMBERS = False                                     # an inode number is where the record lies
    ENTRY_VALUES = ("statx",)
    # the driver's lines: `ISOFS: `, `isofs_fill_super: `, `isofs: `, `zisofs: `, `rock: `, `iso9660: `, `Symlink component flag not implemented`
    KERNEL_PROBLEMS = r"(?i:\bisofs|zisofs|\brock: |iso9660: )(?!.*(?:Microsoft Joliet Level|changing to secondary root|RRIP_1991A))|[Ss]ymlink (?:component|spans)|Attempt to read inode for relocated directory|corrupted directory entry|Interleaved files not (?:yet )?supported|Multi-volume"
    REGISTRY = REGISTRY

    def tool_env(self, prefixes):
        return {"TZ": "UTC", "LC_ALL": "C.UTF-8"}

    def host_argv(self, el, argv, step, img):
        """`$ISOEDIT $IMG WORD ...`: the editor (scripts/isoedit.py) on the image."""
        if argv[0] != "$ISOEDIT":
            return None
        if len(argv) < 3 or argv[1] != str(img):
            raise el.Fatal(f"host step $ISOEDIT: `$ISOEDIT $IMG WORD ...`: {' '.join(argv)[:120]}")
        return ["python3", str(HERE / "isoedit.py"), *argv[1:]]

    # ---- the driver
    def view_options(self, mount):
        return ["ro", *NAMES, *(o for o in mount if o.split("=", 1)[0] in READ_OPTIONS)]

    reader_options = view_options

    @staticmethod
    def options_shown(vm):
        with open("/proc/self/mountinfo", encoding="utf-8", errors="replace") as f:
            x = next(x for x in f if x.split()[4] == vm.MNT)
        return x.split(" - ")[1].split()[2].split(",")

    def view(self, vm, seed):
        """The walk. In a plain tree the names lose their version and separator as rules.md section 7 says, for the contents too, which are looked up by the shown name."""
        asked = sys.argv[sys.argv.index("--opts") + 1].split(",") if "--opts" in sys.argv else []
        kind = tree_of(self.disc(vm.DEV, asked), self.options_shown(vm), asked)
        if kind != "plain":
            return vm.walk(), {**vm.volume(), "iso9660:tree": kind}
        ranges, undefined = vm.ranges_of, vm.undefined
        vm.ranges_of = lambda path, *a, **k: ranges(plain_name(path), *a, **k)
        vm.undefined = lambda path, size: undefined(plain_name(path), size)
        try:
            lines = vm.walk()
        finally:
            vm.ranges_of, vm.undefined = ranges, undefined
        for x in lines:
            if x["type"] != "dir":
                x["path"] = plain_name(x["path"])
        return lines, {**vm.volume(), "iso9660:tree": kind}

    def case_root(self, case):
        import tally_iso9660 as ti
        return ti.folder_of(case)

    def read_case(self, vm, case):
        """The case's folder in the root of the tree that is shown; for a case without one (a state of the volume) the whole tree."""
        p = f"{vm.MNT}/{self.case_root(case)}"
        errors = vm.read_objects([p if os.path.lexists(p) else vm.MNT])
        return "error-on-access" if errors else "reads-as-valid"

    def case_lines(self, lines, case, folder):
        top = "/" + self.case_root(case)
        return [x for x in lines if x["path"].startswith(top + "/")] or lines

    # ---- dump, oracle
    def dump(self, el, img, others, numbers, cmdfile):
        """xorriso's report of the disc, its boot equipment and its tree. The exit and messages of a broken disc stand in it."""
        parts = []
        for a in (["-indev", f"stdio:{img.name}", "-toc", "-pvd_info"], ["-indev", f"stdio:{img.name}", "-report_el_torito", "plain"],
                  ["-indev", f"stdio:{img.name}", "-find", "/", "-exec", "lsdl"]):
            r = el.run_tool([el.tool("xorriso"), "-no_rc", *a], cwd=img.parent)
            text = "\n".join(x for x in r["output"] if not re.match(r"xorriso [\d.]+ |Drive (?:type|current)", x))
            parts.append("$ xorriso " + " ".join(["-no_rc", *a]) + "\n" + text + "\n" + (f"# exit {r['exit']}\n" if r["exit"] else "") + (f"# ended: {r['ended']}\n" if r.get("ended") else ""))
        return "".join(parts)

    def unread_blocks(self, line, facts):
        return []

    def oracle(self, lines, facts, volume):
        return compare(lines, facts, volume)

    def check(self, el, img, others, volume):
        return None

    def other_readers(self, el, img, others):
        """libarchive's list, not graded; libisofs's is in the dump."""
        return [[el.tool("bsdtar"), "-tvf", img.name]]

    def disc(self, img, options=()):
        sys.path[:0] = [p for p in (str(HERE),) if p not in sys.path]
        import isoread
        start = next((int(o[9:]) for o in options if o.startswith("sbsector=")), None)
        if start is None:
            import tally_iso9660 as ti
            start = ti.start_of(img)
        return isoread.Disc(str(img), start)

    def boot_lines(self, el, img):
        d = self.disc(img)
        b, out = d.boot(), []
        for k, e in enumerate(b["entries"] if b and d.pvd is not None else []):
            h, at, left = hashlib.sha256(), e["offset"], max(0, min(e["bytes"], d.n - e["offset"]))
            while left:
                part = d.at(at, min(left, 1 << 20))
                h.update(part)
                at, left = at + len(part), left - len(part)
            out.append({"boot": k, "platform": PLATFORMS.get(e["platform"], str(e["platform"])), "bootable": e["indicator"] == 0x88, "emulation": MEDIA.get(e["media"], str(e["media"])),
                        "load_address": (e["segment"] or 0x7C0) * 16, "offset": e["offset"], "bytes": e["bytes"], "sha256": h.hexdigest()})
        return out

    def disc_fields(self, el, img, options):
        d = self.disc(img, options)
        if d.pvd is None:                                      # a refused disc: the start that the mount was given is all there is to say
            at = [int(o[9:]) for o in options if o.startswith("sbsector=")]
            return {"session_start": at[-1]} if at else {}
        names = (["plain", "rock-ridge"] if d.trees["plain"].rr else ["plain"]) + [k for k in ("joliet", "enhanced") if k in d.trees]
        return {"tree": d.tree_name(), "trees": names, "session_start": d.start}

    def content_steps(self, argv):
        """What a source step of ops.py does to the files whose bytes the generator wrote; the design's `content` says the rest."""
        if Path(argv[0]).name in ("$OPS", "ops.py") and argv[1] == "copy" and len(argv) == 4:
            from contents import view_path
            return [("copy", view_path(argv[2]), view_path(argv[3]))]
        return []

    def plain_volumes(self):
        """The writers over a tree with every kind of object."""
        tree = ("d=$(mktemp -d) && mkdir -p $d/s/a/b/c/d/e/f/g/h/i $d/s/empty && cd $d/s && seq 1 60000 > a/big && printf x > a/b/one && : > none && ln -s a/big link && mkfifo pipe && "
                "mknod chr c 1 3 && printf y > 'Long Name.text' && for i in $(seq 1 60); do echo $i > a/file$i; done && ")
        made = [f"{w} {o} -quiet -o $0 ." for w in ("xorriso -as mkisofs", "mkisofs", "genisoimage") for o in ("", "-R", "-J", "-R -J", "-iso-level 4")]
        return [(["sh", "-c", "export TZ=UTC; rm -f $0; " + tree + m, "$IMG"], 0) for m in made]


FORMAT = Iso9660()
