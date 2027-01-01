"""How the tables of FAT's fixtures (cases_*.py, breaks_*.py) are written, and what make-designs.py makes of them.

An Image is one fixture: its format command, mount options and steps. `with im.case(ID, rule, mistakes, shows)` names the case that the
steps after it belong to. In names and addresses `@` is the case's folder, /cases/<ID>; a case with root=True has none and `@` is the root.
Files that are on a disk for no case stand under `with im.left(FOLDER)`: the disk keeps them, in a folder of that name, and nothing counts them.
The folders on a disk have the names that the cases had when it was designed; catalog/fat/names.tsv says which case a folder is now.
Steps go in the order they are written; those on the mounted volume (w, mk, vm, ops) before or after those on the unmounted image (ed, host).
Contents are the generator's; every name of a file is its identity. Python 3.9+, standard library only."""
import csv
import json
import re
from pathlib import Path

SEED = "fat"
SERIAL = ["--invariant", "-i", "1234abcd"]
BASES = {   # the format command and size of the plain volumes: every option said, a cluster a user of that size would not wonder at
    "12": (["mkfs.fat", *SERIAL, "-F", "12", "$IMG"], "1440K"),
    "16": (["mkfs.fat", *SERIAL, "-F", "16", "-s", "4", "$IMG"], "16M"),
    "32": (["mkfs.fat", *SERIAL, "-F", "32", "-s", "1", "$IMG"], "40M")}
IMAGES = {}          # slug -> Image, in the order of the tables
RULES = {}           # case -> (rule, note)
OK = []              # (check, case, reason): what the rules' checks may find and why that is right (rule-ok.tsv)


def _folders():
    """{case or (case, image): the name of its folder on the disks, on that disk}, from names.tsv; a case that took another one in keeps its own folder."""
    with (Path(__file__).resolve().parents[4] / "catalog" / "fat" / "names.tsv").open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    own = [r for r in rows if not re.match(r"FAT-(VAL|GRD|DMG|CHK)-", r["old"]) and r["old"] and not r["reason"].startswith("merged")]     # a name of the first form: a later round renames the case, not the folder
    return {**{r["new"]: r["old"] for r in own}, **{(r["new"], r["new_image"]): r["old"] for r in own}}


FOLDERS = _folders()


class Case:
    def __init__(self, im, cid, mistakes, shows, root, at, folder=None):
        self.im, self.id, self.mistakes, self.shows, self.root, self.at, self.folder = im, cid, mistakes, shows, root, at, folder or FOLDERS.get((cid, im.slug)) or FOLDERS.get(cid, cid)

    def __enter__(self):
        self.outer, self.im.now = self.im.now, self
        return self

    def __exit__(self, *_):
        self.im.now = self.outer


class Image:
    def __init__(self, slug, base="16", fmt=None, size=None, mount=(), mtype=None, purpose="", readonly=False, variant=None, page_only=False, defer=False, **extra):
        if slug in IMAGES:
            raise ValueError(f"two images are named {slug}")
        argv, sz = BASES[base] if base else (None, None)
        self.slug, self.base, self.purpose, self.mount, self.mtype, self.readonly, self.extra = slug, base, purpose, list(mount), mtype, readonly, extra
        self.defer = defer
        self.page_only = page_only                             # its names need a code page that the trial's kernel has not: only the build can tell
        self.format, self.size = fmt if fmt is not None else argv, size or sz
        self.steps, self.source, self.cases, self.now, self.variant = [], [], {}, None, variant
        IMAGES[slug] = self

    def case(self, cid, rule=None, mistakes="", shows="", root=False, note="", at=None, held=None, elsewhere=None, folder=None):
        """`at`: the path of the case's object where it is not in the case's folder. `folder`: the name on the disk of its folder, where names.tsv does not give it. A rule is given once for a case of several images."""
        if rule is not None:
            if RULES.setdefault(cid, (expand(rule), note))[0] != expand(rule):
                raise ValueError(f"{cid}: two rules")
        for check, reason in (("held-before", held), ("elsewhere", elsewhere)):
            if reason and (check, cid) not in [x[:2] for x in OK]:
                OK.append((check, cid, reason))
        c = self.cases.get(cid) or Case(self, cid, mistakes, shows, root, at, folder)
        if cid not in self.cases:
            self.cases[cid] = c
            if not root:
                self._vm(["mkdir", f"$MOUNT/cases/{c.folder}"], cid)
        return c

    def left(self, folder, root=False):
        """Files of the disk that belong to no case: `with im.left(FOLDER)` for the steps that make them."""
        c = Case(self, None, "", "", root, None, folder)
        if not root:
            self._vm(["mkdir", f"$MOUNT/cases/{c.folder}"])
        return c

    # ---- the steps
    def _case(self):
        return [self.now.id] if self.now and self.now.id else None

    def _add(self, argv, where, case=None, **more):
        s = {"argv": [str(a) for a in argv], **({"where": "host"} if where == "host" else {}), **({"case": case} if case else {}), **more}
        self.steps.append(s)

    def _vm(self, argv, cid=None, **more):
        self._add(argv, "vm", [cid] if cid else self._case(), **more)

    def _at(self, text, mounted):
        top = "" if self.now is None or self.now.root else f"/cases/{self.now.folder}"
        return re.sub(r"@(?=/|:|$)", lambda m: ("$MOUNT" if mounted else "") + top, str(text))

    def path(self, name):
        return name if name.startswith("@") or name.startswith("$") else "@/" + name.lstrip("/")

    def w(self, name, size=700, ranges=None, identity=None):
        """A file of the generator's bytes; size 0: an empty one."""
        p = self._at(self.path(name), True)
        if not size and not ranges:
            return self._vm(["touch", p])
        ident = identity or p.replace("$MOUNT", "")
        self._vm(["$CONTENT", "write", p, "--seed", "$SEED", "--identity", ident, *(["--ranges", ranges] if ranges else ["--size", str(size)])])

    def mk(self, *names):
        self._vm(["mkdir", *[self._at(self.path(n), True) for n in names]])

    def rm(self, *names):
        self._vm(["rm", *[self._at(self.path(n), True) for n in names]])

    def vm(self, *argv, **more):
        self._vm([self._at(a, True) for a in argv], None, **more)

    def attr(self, name, value):
        self.vm("$OPS", "attr", self.path(name), hex(value))

    def names(self, folder, first, last, pattern="F%03d.TXT", remove=False):
        self.vm("$OPS", "unnames" if remove else "names", self.path(folder) if folder else "@", first, last, pattern)

    def raw(self, folder, *hexes):
        """Empty files whose names are bytes that no argument can hold."""
        self.vm("$OPS", "create", self.path(folder) if folder else "@", *hexes)

    def pieces(self, times, size, *files):
        """Files written in turn, `size` bytes at a time: chains in pieces."""
        self.vm("$OPS", "append", times, size, *[self.path(f) for f in files], "--root", "$MOUNT", "--seed", "$SEED")

    def boot(self):
        self._add(["sync"], "vm")

    def ed(self, *argv, **more):
        self._add(["$FATEDIT", "$IMG", *[self._at(a, False) for a in argv]], "host", self._case(), **more)

    def host(self, *argv, **more):
        self._add([self._at(a, False) for a in argv], "host", self._case(), **more)

    def src(self, name, size=700):
        """A file of the host's source tree ($SRC), for mcopy; its identity is its own name below the root."""
        s = {"argv": ["touch", f"$SRC/{name}"] if not size else ["$CONTENT", "write", f"$SRC/{name}", "--seed", "$SEED", "--identity", f"/{name}", "--size", str(size)]}
        if self.now:
            s["case"] = self._case()
        self.source.append(s)

    # ---- the design
    def design(self, defaults):
        cfg = {"size": self.size, "exact_size": True, "format": self.format}
        given = {o.split("=", 1)[0] for o in self.mount}
        if self.mtype:
            cfg["mount_type"] = self.mtype
        cfg["mount"] = list(defaults(self.mtype or "vfat", self.mount))
        if self.mtype == "msdos" and not given & {"nocase", "dotsOK"}:
            cfg["mount"].append("quiet")                       # phase2.py knows the driver by it
        if self.readonly:
            cfg["read_only"] = True
        d = {"slug": self.slug, "purpose": self.purpose or "; ".join(self.cases), "seed": SEED, "configuration": cfg}
        if self.source:
            d["source"] = self.source
        if self.defer:                                         # everything on the mounted volume first, in one mount: what is edited is not written over
            self.steps = [s for s in self.steps if s.get("where") != "host"] + [s for s in self.steps if s.get("where") == "host"]
        d["steps"] = self.steps
        if not self.readonly and self.steps[0].get("where") != "host":
            cfg["one_boot"] = True                             # the format and the steps in one boot: it needs a step on the mounted volume
        told = {c for s in self.source + self.steps for c in s.get("case") or []}
        silent = [c for c in self.cases if c not in told]
        makes = lambda s: s["argv"][0] in ("$CONTENT", "touch", "$OPS") or s["argv"][2:3] == ["file"]          # noqa: E731
        for c in silent:
            whose = re.match(r"/cases/([^/]+)/", self.cases[c].at or "")
            if whose:                                          # a second case of a file that stands in the folder of the first
                s = next(s for s in self.steps if makes(s) and any(f"/cases/{whose[1]}/" in a for a in s["argv"]))
                s["case"] = (s.get("case") or []) + [c]
            else:                                              # the format command alone makes these: the first file written shows them
                free = [s for s in [*self.steps, *self.source] if makes(s) and s.get("silent", "case" not in s)]
                free[0].setdefault("case", []).append(c)
                free[0]["silent"] = True
        for s in self.steps + self.source:
            s.pop("silent", None)
        d.update(self.extra)
        return d


def expand(rule):
    """The short names of the tables: `entry.attr=1` is fat:entry.attr=1."""
    if rule == "-":
        return rule
    rule = re.sub(r"(?<=[=<>])0x[0-9a-fA-F]+", lambda m: str(int(m[0], 16)), rule)
    rule = re.sub(r"!(lfn\.slots|dir\.(?:deleted_slots|orphans|deleted|labels|long|plain))(?![\w.])", r"\1=0", rule)     # counts are there as 0
    return " | ".join(" & ".join(re.sub(r"^(!?)(?!fat:)", r"\1fat:", a.strip()) for a in alt.split(" & ")) for alt in rule.split(" | "))


def vol(slug, bits, *args, size=None, tree=True, tool=None, **k):
    """An image whose format command has options of its own, with the tree of a volume in use."""
    bits = str(bits)
    c = k.pop("clusters", None)
    plain = {"16": ["-s", "4"], "32": ["-s", "1"]}.get(bits, []) if "-s" not in args else []
    im = Image(slug, None, [tool or "mkfs.fat", *(SERIAL if tool is None else SERIAL[1:]), "-F", bits, *plain, *map(str, args), "$IMG"], size or BASES[bits][1], **k)
    im.base = bits
    if tool:
        im.extra["writers"] = {"dosfstools": "3.0.17"}
    if tree and not im.readonly:
        used(im, c)
    return im


def forms(im, *rows):
    """Cases that the volume as a whole is: (ID, rule, mistakes, shows)."""
    for r in rows:
        with im.case(*r[:4], root=True):
            pass


def brk(cid, bits, mistakes, purpose, *args, shows="", root=False, slug=None, folder=None, **kw):
    """The image of a broken form, its case open: `with brk(...) as im`. The image has the case's name in lower case, or `slug`."""
    im = vol(slug or cid.lower(), bits, *args, purpose=purpose, **kw)
    im.brk = True                                              # a sound volume with one break laid over it
    c = im.case(cid, "-", mistakes, shows, root=root, folder=folder, note="a broken form: its design names the reader that shows it (break-shows.tsv)")
    return Broken(im, c)


class Broken:
    """`with` over a case that gives the image."""
    def __init__(self, im, case):
        self.im, self.case = im, case

    def __enter__(self):
        self.case.__enter__()
        return self.im

    def __exit__(self, *_):
        self.case.__exit__()


DOT, DOTDOT = "hex:2e" + "20" * 10, "hex:2e2e" + "20" * 9
GONE = {"12": 15, "16": 13, "32": 15}                          # the first cluster of the deleted /GONE.DAT of used(): its data are still there


def old_folder(im, at, own=0, name="OLDFILE.TXT", dots=True):
    """What a deleted folder left at an address: ., .. and an entry for the first cluster of /GONE.DAT, an end marker behind them."""
    if dots:
        im.ed("entry", f"{at}+0", DOT, "0x10", own, 0)
        im.ed("entry", f"{at}+32", DOTDOT, "0x10", 0, 0)
    n = 64 if dots else 0
    im.ed("entry", f"{at}+{n}", name.partition(".")[0].ljust(8) + name.partition(".")[2].ljust(3), "0x20", GONE[im.base], 500)
    im.ed("fill", f"{at}+{n + 32}", 32, 0)


def used(im, clusters=None):
    """The tree of a volume in use, before any case: files of every size against a cluster, long names, folders below folders, two files in
    pieces, a deleted file whose data stays. The steps carry no case, so that the images that share it build it once."""
    c = clusters or {"12": 512, "16": 2048, "32": 512}[im.base]
    now, im.now = im.now, None
    im.w("/README.TXT", 1500)
    im.mk("/Long folder name")
    im.w("/Long folder name/A long file name.txt", 3 * c + 100)
    im.mk("/Long folder name/Second folder")
    im.w("/Long folder name/Second folder/DEEP.BIN", 2 * c)
    im.w("/GONE.DAT", 3 * c)
    im.w("/EMPTY.TXT", 0)
    im.pieces(4, c, "/PIECES1.BIN", "/PIECES2.BIN")
    im.w("/BIG.BIN", 20 * c + 7)
    im.w("/After the big one.data", c + 1)
    im.vm("sync")
    im.rm("/GONE.DAT")
    im.now = now


def dump(d):
    return json.dumps(d, indent=1, ensure_ascii=True) + "\n"
