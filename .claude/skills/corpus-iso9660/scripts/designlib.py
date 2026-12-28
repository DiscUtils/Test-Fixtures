"""Builders of ISO 9660 designs: the source tree a writer reads, the writer's command, later sessions and edits, as steps of a design.

    im = Image("iso9660-files", XORRISO + ["--norock"], purpose="...")
    with im.case("FILE-001", shows="..."):          a folder FILE001 for the case; root=True: none (a state of the volume)
        im.w("A.DAT", 3000)                         generated content; names are relative to the case's folder, with a leading / to the root of the disc
        im.ed("record", im.at("A.DAT"), "size=5")   the field editor (isoedit.py) after the writer

The cases tag the steps made in their block. What the tree cannot say by a step of its own is told to the writer by options: `im.opt(...)`.
Python 3.10+, standard library only."""
import fnmatch
import json
import re
from pathlib import Path

SEED = "iso9660"
XORRISO = ["xorriso", "-no_rc", "-as", "mkisofs"]
MKISOFS = ["mkisofs", "-quiet"]
GENISOIMAGE = ["genisoimage", "-quiet"]
MAKEFS = ["makefs", "-t", "cd9660"]
TIME = 992606400                                               # 2001-06-15 12:00:00 UTC, of everything without a time of its own
ATIME = 2000000000                                             # above every other time and the clock, so that no reading of the tree moves it (relatime)
IMAGES, OK = {}, []


def folder(cid):
    return cid.replace("ISO9660-", "").replace("-", "")


def shows(cid):
    """What a wrong reader returns, from the record's notes, which begin with it."""
    import records
    n = re.sub(r"\s+", " ", records.load()[cid]["notes"])
    n = re.sub(r"^Mistakes?: ", "", n)
    return (n[:1].upper() + n[1:])[:700]


def _accept():
    """catalog/iso9660/accept.tsv: the images (a pattern), a part of what the build names, and why that is right: what the driver reads wrongly, mostly."""
    p = Path(__file__).resolve().parents[4] / "catalog" / "iso9660" / "accept.tsv"
    return [x.split("\t") for x in p.read_text(encoding="utf-8").splitlines()[1:]] if p.is_file() else []


class Case:
    def __init__(self, im, cid, shows, root):
        self.im, self.id, self.shows, self.root = im, cid, shows, root

    def __enter__(self):
        self.before, self.im.now = self.im.now, self
        return self

    def __exit__(self, *a):
        self.im.now = self.before


class Image:
    """fmt: the writer's words; $IMG and $SRC are added where they are not named. also: the rules a broken image breaks. env: variables the writer runs with."""
    def __init__(self, slug, fmt, purpose="", also=(), start=None, mount=(), env=None, **extra):
        if slug in IMAGES:
            raise ValueError(f"two images are named {slug}")
        self.slug, self.fmt, self.purpose, self.also, self.start, self.extra = slug, list(fmt), purpose, set(also), start, extra
        self.env = env or {}
        self.source, self.steps, self.cases, self.now, self.made, self.after, self.mount, self.accepted = [], [], {}, None, set(), [], list(mount), []
        IMAGES[slug] = self

    def case(self, cid, shows="", root=False, elsewhere=None):
        cid = cid if cid.startswith("ISO9660-") else "ISO9660-" + cid
        if elsewhere:
            OK.append(("elsewhere", cid, elsewhere))
        c = self.cases.setdefault(cid, Case(self, cid, shows, root))
        if not root and not c.root:
            with c:
                self.dir("")
        return c

    # ---- the source tree
    def at(self, name=""):
        """A path in the disc's source tree: of the case's folder, or from the root with a leading /."""
        if name.startswith("/") or self.now is None or self.now.root:
            return "/" + name.strip("/")
        return "/" + folder(self.now.id) + ("/" + name if name else "")

    def _add(self, argv, host=False, late=False):
        case = [self.now.id] if self.now else None
        step = {"argv": [str(a) for a in argv], **({"where": "host"} if host else {}), **({"case": case} if case else {})}
        (self.steps if host else self.after if late else self.source).append(step)

    def dir(self, *names):
        for n in names:
            p = self.at(n)
            if p != "/" and p not in self.made:
                parts, new = p.strip("/").split("/"), []
                for k in range(1, len(parts) + 1):
                    q = "/" + "/".join(parts[:k])
                    if q not in self.made:
                        self.made.add(q)
                        new.append("$SRC" + q)
                self._add(["mkdir", *new])

    def _up(self, p):
        up = p.rsplit("/", 1)[0]
        if up:
            self.dir(up)

    def w(self, name, size=700, ranges=None):
        """A file of generated content, SIZE bytes, or in these ranges (OFFSET:LENGTH,...), with holes between them."""
        p = self.at(name)
        self._up(p)
        if not size and not ranges:
            return self._add(["touch", "$SRC" + p])
        self._add(["$CONTENT", "write", "$SRC" + p, "--seed", "$SEED", "--identity", p, *(["--ranges", ranges] if ranges else ["--size", str(size)])])

    def many(self, *names, size=0):
        for n in names:
            self.w(n, size)

    def ops(self, word, name, *a, late=False):
        """A step of ops.py on a path of the tree."""
        p = self.at(name)
        if word not in ("times", "at"):
            self._up(p)
        self._add(["$OPS", word, "$SRC" + (p if p != "/" else ""), *a], late=late)

    def do(self, *argv, late=False):
        """A tool of the steps' allow-list; `@name` is a path of the tree."""
        self._add(["$SRC" + self.at(a[1:]) if str(a).startswith("@") else a for a in argv], late=late)

    def link(self, name, target):
        self._up(self.at(name))
        self._add(["ln", "-s", target, "$SRC" + self.at(name)])

    def time(self, name, modify, access=None):
        """Seconds since the epoch, set after everything else in the tree."""
        self.ops("at", name, modify, ATIME if access is None else access, late=True)

    def opt(self, *words):
        self.fmt += [str(x) for x in words]

    # ---- after the writer
    def ed(self, *words):
        self._add(["$ISOEDIT", "$IMG", *words], host=True)

    def host(self, *argv):
        self._add(argv, host=True)

    def design(self):
        fmt = self.fmt + ([] if "$IMG" in " ".join(self.fmt) else ["-o", "$IMG"] if self.fmt[0] != "makefs" else ["$IMG"])
        fmt += [] if "$SRC" in " ".join(self.fmt) else ["$SRC"]
        source = [*self.source, {"argv": ["$OPS", "times", "$SRC", str(TIME), str(ATIME)]}, *self.after]
        steps = [dict(s) for s in self.steps]
        source = [dict(s) for s in source]
        told = {c for s in source + steps for c in s.get("case") or []}
        silent = [c for c in self.cases if c not in told]
        if silent:                                             # the writer alone makes these: the first step of the tree carries them
            source[0]["case"] = (source[0].get("case") or []) + silent
        for s in source:
            s.setdefault("case", [next(iter(self.cases))])
        d = {"slug": self.slug, "purpose": self.purpose or "; ".join(self.cases), "seed": SEED, "configuration": {"size": "none", "format": fmt, **({"format_env": self.env} if self.env else {}), "mount": self.mount},
             "source": source, "steps": steps, "shows": {c: x.shows or shows(c) for c, x in self.cases.items()}, **self.extra}
        ok = [{"text": t, "reason": why} for t, why in self.accepted] + [{"text": t, "reason": why} for image, t, why in _accept() if fnmatch.fnmatch(self.slug, image)]
        if ok:
            d["accepted"] = ok
        if not steps:
            d.pop("steps")
        return d


def dump(d):
    """The design's text: one step on a line."""
    out = []
    for k, v in d.items():
        if k in ("source", "steps"):
            v = "[\n  " + ",\n  ".join(json.dumps(s, ensure_ascii=False) for s in v) + "\n ]"
        elif k in ("shows", "content"):
            v = "{\n  " + ",\n  ".join(f"{json.dumps(a, ensure_ascii=False)}: {json.dumps(b, ensure_ascii=False)}" for a, b in v.items()) + "\n }"
        else:
            v = json.dumps(v, ensure_ascii=False)
        out.append(f' {json.dumps(k)}: {v}')
    return "{\n" + ",\n".join(out) + "\n}\n"
