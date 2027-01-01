"""How exFAT's designs are written. An Image is one fixture: its format command and steps; `with im.case(ID, rule, shows)` names the case that the steps
after it belong to. In names `@` is the case's folder, /cases/<ID>; with root=True there is none and `@` is the root.

plain=True takes the engine's /cases away again before anything else and opens the volume anew, so that the first file gets the root entries and clusters
that the catalog's records count with. Every edit of a record then holds as it is written there: records.py's edits() turns them into one command of the
field editor. Contents are the generator's; the path of a file is its identity. Python 3.9+, standard library only."""
import csv
import json
import re
from pathlib import Path

SEED = "exfat"
SERIAL = ["-i", "0x12345678"]
IMAGES = {}          # slug -> Image, in the order of the tables


def _folders():
    """catalog/exfat/names.tsv: case -> the name its folder /cases/<name> was built with. A merged case's folder is the survivor's no more."""
    p = Path(__file__).resolve().parents[4] / "catalog" / "exfat" / "names.tsv"
    with p.open(encoding="utf-8", newline="") as f:
        return {r["new"]: r["old"] for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE) if r["old"] and r["new"] not in ("", "-") and not r["reason"].startswith("merged")}


FOLDERS = _folders()


def folder(cid):
    """The name of a case's folder on the disk."""
    return FOLDERS.get(cid, cid)


class Case:
    def __init__(self, im, cid, shows, root):
        self.im, self.id, self.shows, self.root, self.forms = im, cid, shows, root, []
        self.folder = folder(cid)

    def __enter__(self):
        self.outer, self.im.now = self.im.now, self
        return self

    def __exit__(self, *_):
        self.im.now = self.outer


def _accept():
    """catalog/exfat/accept.tsv: image, a part of what the build names, and why that is right (what the driver reads wrongly, mostly)."""
    p = Path(__file__).resolve().parents[4] / "catalog" / "exfat" / "accept.tsv"
    return [x.split("\t") for x in p.read_text(encoding="utf-8").splitlines()[1:]] if p.is_file() else []


ACCEPT = _accept()


class Image:
    def __init__(self, slug, fmt, size="16M", plain=False, mount=(), purpose="", **extra):
        if slug in IMAGES:
            raise ValueError(f"two images are named {slug}")
        self.slug, self.size, self.mount, self.purpose, self.extra = slug, size, list(mount), purpose, extra
        self.format = [fmt[0], *([] if fmt[0] != "mkfs.exfat" or "-i" in fmt else SERIAL), *fmt[1:], "$IMG"]
        self.steps, self.cases, self.bares, self.now = [], {}, {}, None
        if plain:
            self.vm("rmdir", "$MOUNT/cases")
            self.reopen()
        IMAGES[slug] = self

    def case(self, cid, shows="", root=False, forms=()):
        """forms: rules that must each hold on an object of the case (make-designs.py try): a record that is about more than one object."""
        c = self.cases.get(cid)
        if c is None:
            c = self.cases[cid] = Case(self, cid, shows, root)
            if not root:
                self._add(["mkdir", f"$MOUNT/cases/{folder(cid)}"], [cid])
        c.forms += [expand(x) for x in forms]
        return c

    def bare(self, name):
        """A folder /cases/<name> on the disk that no case has: its files are part of the image, and no step names a case."""
        c = self.bares.get(name)
        if c is None:
            c = self.bares[name] = Case(self, None, "", False)
            c.folder = name
            self._add(["mkdir", f"$MOUNT/cases/{name}"])
        return c

    def _add(self, argv, case=None, host=False):
        case = case or ([self.now.id] if self.now and self.now.id else None)
        self.steps.append({"argv": [str(a) for a in argv], **({"where": "host"} if host else {}), **({"case": case} if case else {})})

    def at(self, text):
        top = "" if self.now is None or self.now.root else f"/cases/{self.now.folder}"
        return re.sub(r"^@(?=/|$)", "$MOUNT" + top, str(text))

    def vm(self, *argv):
        self._add([self.at(a) for a in argv])

    def path(self, name):
        return name if name[:1] in "@$" else "@/" + name.lstrip("/")

    def w(self, name, size=700, ranges=None):
        p = self.at(self.path(name))
        if not size and not ranges:
            return self.vm("touch", p)
        self.vm("$CONTENT", "write", p, "--seed", "$SEED", "--identity", p.replace("$MOUNT", ""), *(["--ranges", ranges] if ranges else ["--size", str(size)]))

    def pieces(self, times, size, *files):
        self.vm("$OPS", "append", times, size, *[self.at(self.path(f)) for f in files], "--root", "$MOUNT", "--seed", "$SEED")

    def names(self, folder, first, last, pattern, remove=False):
        self.vm("$OPS", "unnames" if remove else "names", self.path(folder) if folder else "@", first, last, pattern)

    def abc(self, size=4096):
        """The files of most records: a in two pieces with b between them."""
        self.w("/a.bin", ranges=f"0:{size}")
        self.w("/b.bin", size)
        self.w("/a.bin", ranges=f"{size}:{size}")

    def reopen(self):
        """The driver looks for free clusters from the start of the heap again."""
        self.vm("umount", "$MOUNT")
        self.vm("mount", "-t", "exfat", "-o", ",".join(self.mount or ["iocharset=utf8"]), "$DEV", "$MOUNT")

    def ed(self, *argv):
        self._add(["$EXFATEDIT", "$IMG", *argv], host=True)

    def host(self, *argv):
        self._add(argv, host=True)

    def design(self):
        cfg = {"size": self.size, "exact_size": True, "format": self.format, "mount": self.mount or ["iocharset=utf8"], "one_boot": True}
        d = {"slug": self.slug, "purpose": self.purpose or "; ".join(self.cases), "seed": SEED, "configuration": cfg, "steps": self.steps}
        told = {c for s in self.steps for c in s.get("case") or []}
        silent = [c for c in self.cases if c not in told]
        if silent:                                             # the format command alone makes these: the first file written shows them
            s = next(s for s in self.steps if s["argv"][0] in ("$CONTENT", "touch", "$OPS"))
            s["case"] = (s.get("case") or []) + silent
        d["shows"] = {c: x.shows for c, x in self.cases.items()}
        d.update(self.extra)
        ok = [{"text": t, "reason": why} for slug, t, why in ACCEPT if slug == self.slug]
        if ok:
            d["accepted"] = ok
        return d


def expand(rule):
    """The short names of the tables: `entry.attr=1` is exfat:entry.attr=1."""
    if rule == "-":
        return rule
    return " | ".join(" & ".join(re.sub(r"^(!?)(?!!|exfat:)", r"\1exfat:", re.sub(r"(?<=[=<>])0x[0-9a-fA-F]+", lambda m: str(int(m[0], 16)), a.strip())) for a in alt.split(" & "))
                      for alt in rule.split(" | "))


def dump(d):
    return json.dumps(d, indent=1, ensure_ascii=True) + "\n"
