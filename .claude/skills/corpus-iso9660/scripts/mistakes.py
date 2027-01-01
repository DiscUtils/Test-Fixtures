"""The mistakes of careless readers for wrongreaders.py. Each is isoread.py's reader, with SHOWN behind it, with a few lines changed: pairs of a text that stands once in that source, and what the
careless reader has in its place. OF says which mistake each case has, for all its images or for one (`<image> <case>`); `kind: why` stands where no reader of this kind can be named. SIBLING names the
image without the case on which the mistake must do no harm, where the image's own state before its edits is none. This file has the frame and the broken images of the descriptors, sessions, boot
catalogs and files; mistakes_*.py the others. Imported, not run."""
from pathlib import Path

HERE = Path(__file__).resolve().parent
ALL, OF, SIBLING = {}, {}, {}                                  # ALL: name -> (what it does wrong, [(old, new)])


class Endless(Exception):
    """The reader never ends."""


class Refused(Exception):
    """The reader opens no volume."""


# What a user of the reader gets besides the listing. A part of the source like isoread.py: a mistake may be in it.
SHOWN = '''

IDS = {"system": (8, 32), "label": (40, 32), "volume set": (190, 128), "publisher": (318, 128), "preparer": (446, 128), "application": (574, 128), "copyright": (702, 37), "abstract": (739, 37), "bibliography": (776, 37)}
DATES = {"created": 813, "modified": 830, "expires": 847, "effective": 864}


def identifier(d, o, n):
    return d.at(o, n).rstrip(b" \\0").decode("utf-8", "backslashreplace")


def opened(path, start):
    d = Disc(path, start)
    if d.pvd is None:
        raise Refused(d.refusal)
    return d


def info(d):
    out = {k: identifier(d, d.pvd + o, n) for k, (o, n) in IDS.items()}
    if d.tree_name() == "joliet":                              # the label of the tree that is listed
        out["label"] = d.at(d.trees["joliet"].vd + 40, 32).decode("utf-16-be", "replace").rstrip(" \\0")
    out.update({k: date17(d.at(d.pvd + o, 17)) for k, o in DATES.items()})
    return out


def boots(d):
    """[what the reader says of each boot entry], in the order of the catalog, or {"fails": why} when the catalog cannot be read."""
    b, out = d.boot(), []
    if b and b["beyond"]:
        return {"fails": "the catalog lies outside the image"}
    for e in b["entries"] if b else []:
        fails = "the image leaves the disc" if e["offset"] + e["bytes"] > d.n else None
        out.append({"platform": e["platform"], "bootable": e["indicator"] == 0x88, "emulation": {0: "none", 1: "floppy-1.2", 2: "floppy-1.44", 3: "floppy-2.88", 4: "hard-disk"}.get(e["media"], str(e["media"])),
                    "load_address": (e["segment"] or 0x7C0) * 16, "offset": e["offset"], "bytes": e["bytes"], "image": (e["offset"], e["bytes"]), "fails": fails})
    return out
'''
BOOTED = '    b, out = d.boot(), []\n'
OPENED = "        raise Refused(d.refusal)\n    return d\n"


def m(name, what, *changes, sibling=None):
    if name in ALL:
        raise ValueError(f"two mistakes are named {name}")
    ALL[name] = (what, list(changes))
    if sibling:
        SIBLING[name] = sibling
    return name


def of(cases, *names):
    """cases: `ISO9660-VAL-VD-011, ISO9660-DMG-VD-027`, or an image's name before one."""
    for c in cases.split(","):
        *image, c = c.split()
        OF.setdefault(" ".join([*image, c]), []).extend(names)


def of_image(slug, case):
    return OF.get(f"{slug} {case}") or OF.get(case) or []


def source(name=None):
    """The reader's text, with the mistake."""
    text = (HERE / "isoread.py").read_text(encoding="utf-8").partition("\ndef main():")[0] + SHOWN
    for old, new in ALL[name][1] if name else ():
        if text.count(old) != 1:
            raise ValueError(f"{name}: stands {text.count(old)} times in the source: {old[:100]!r}")
        text = text.replace(old, new)
    return text


def refusing(name, what, test, sibling=None):
    """A reader that opens no volume when `test` holds of the disc d."""
    return m(name, what, (OPENED, OPENED.replace("    return d\n", f"    if {test}:\n        raise Refused({name!r})\n    return d\n")), sibling=sibling)


# ---- lines that several of them change

BLOCK = "        self.bs = d.le16((d.pvd if kind != \"plain\" else vd) + 128)   # ECMA-119 9.5.1: the same in every descriptor; the primary one's holds\n"
SIZES = "        if self.bs in (512, 1024, 2048):\n"
START = "        self.start = start if start is not None else self.sessions[-1] if self.sessions else 0\n"
PRIMARY = "        self.pvd = self.primaries[0] if self.primaries else None\n"
SECOND_TREE = "                    k = ESCAPES.get(self.at(o + 88, 3))\n"
ENDS = "            if b[0] == 255:\n                return out, True, gaps\n"
TOLD = "            out.append((k * SECTOR, b[0], b[6]))\n"
GROUP = "            if last and last.flags & 0x80 and not last.dir and not r.dir and r.id == last.id:\n"
KEEPS = "        return [g for g in out if g[0].dir or not all(r.flags & 4 for r in g)]\n"
WHOLE = "        for r in n.recs:\n            at, left = r.ext + r.xar, r.size\n"
UNITS = "            if not r.fus or not r.gap:\n"
INSIDE = '                if o + k > d.n:\n                    raise ValueError("behind the end of the image")\n'
IS_DIR = "        return bool(self.flags & 2)\n"
OFFSET = ' or not -48 <= struct.unpack("b", b[6:7])[0] <= 56'
RECORD17 = '        o = (self.start + 17) * SECTOR\n'
CHOICE = '        return "rock-ridge" if t["plain"].rr else "joliet" if own else "enhanced" if "enhanced" in t else "plain"\n'
ENHANCED = '                elif t == 2 and v == 2 and "enhanced" not in self.trees:\n'
SIZE = "        return z[4] if z else s[0] if s else sum(r.size for r in n.recs)\n"

DATED = "    out.update({k: date17(d.at(d.pvd + o, 17)) for k, o in DATES.items()})\n"
# ---- broken descriptors

of("iso9660-grd-vd-026 ISO9660-GRD-VD-026", m("block-size-not-tested", "multiplies by any block size that is recorded", (SIZES, "        if True:\n")))
of("ISO9660-DMG-VD-027", m("reads-on-for-a-terminator", "goes on until a sector of type 255, also behind the end of the image", (
    "        while (k + 1) * SECTOR <= self.n and k < start + 16 + 256:\n", "        while True:\n            if k * SECTOR > self.n:\n                raise Endless\n"),
    ("                return out, False, gaps\n            out.append", "                k += 1\n                continue\n            out.append")))
of("iso9660-chk-vd-028 ISO9660-CHK-VD-028", m("sector-16-without-its-identifier", "takes sector 16 for the primary descriptor and does not look at its identifier", (PRIMARY, "        self.pvd = (self.start + 16) * SECTOR\n")))
of("ISO9660-CHK-VD-029", m("primary-of-version-1-only", "looks for a primary descriptor of version 1, and without one shows an empty root", ("        self.nodes[\"/\"], todo = n, [(n, (self.root.ext,))]\n", "        self.nodes[\"/\"], todo = n, [(n, (self.root.ext,))] if self.d.at(self.d.pvd + 6, 1) == b\"\\1\" else []\n")))
of("ISO9660-CHK-VD-033", m("ends-at-an-unknown-type", "takes a descriptor of a type that it does not know for the end of the set", (TOLD, "            if 3 < b[0] < 255:\n                return out, True, gaps\n" + TOLD)))
of("ISO9660-GRD-VD-030", m("no-record-of-length-0", "takes a root record of length 0 for no record: an empty root", ("        root = Dir(self, r.ext, r.xar, r.size, r, None, \"/\")\n", "        root = Dir(self, r.ext, r.xar, r.size if r.len else 0, r, None, \"/\")\n")))
of("ISO9660-DMG-VD-031", m("last-primary", "takes the last primary descriptor of the set", (PRIMARY, PRIMARY.replace("[0]", "[-1]"))))
of("ISO9660-DMG-VD-032", m("zeros-behind-the-end", "gives zeros for what of a file lies behind the end of the image", (INSIDE, "                if o + k > d.n:\n                    yield d.b[o:max(o, d.n)]\n                    yield o + k - max(o, d.n)\n                    continue\n")))
of("ISO9660-CHK-VD-029", m("terminator-of-version-1-only", "takes a terminator of another version for none and reads on", (ENDS, ENDS.replace("b[0] == 255", "b[0] == 255 and b[6] == 1"))))

# ---- sessions

of("ISO9660-DMG-SESSION-008", m("earlier-session-instead", "shows the session before when the last one has no primary descriptor, and says nothing", (START, START + "        if self.primary_at(self.start) is None:\n            self.start = self.sessions[-1] if self.sessions else 0\n")))
of("ISO9660-GRD-SESSION-009", m("steps-by-the-volume-size", "goes from session to session by the volume space size, whatever it is", (START, """        at = 32 if self.primary_at(32) is not None else 0
        while self.primary_at(at) is not None:
            step = -(-self.le32(self.primary_at(at) + 80) // 32) * 32
            if not step:
                raise Endless
            at += step
""" + START)))

# ---- files

of("ISO9660-GRD-FILE-019", m("waits-for-the-last-section", "gives a file out when its last section comes", (KEEPS, "        return [g for g in out if (g[0].dir or not all(r.flags & 4 for r in g)) and not g[-1].flags & 0x80]\n")))
of("ISO9660-GRD-FILE-020", m("short-files-are-whole", "ends a file where the image ends, without an error", (INSIDE, "")))
of("ISO9660-GRD-INTERLEAVE-005", m("a-gap-is-interleaved", "takes a file with a gap for an interleaved one, in units of at least one block", (UNITS, "            if not r.gap:\n"), ("                k = min(left, r.fus * self.bs)\n", "                k = min(left, (r.fus or 1) * self.bs)\n"),
                               ("                at, left = at + r.fus + r.gap, left - k\n", "                at, left = at + (r.fus or 1) + r.gap, left - k\n")))

# ---- broken boot catalogs

FATAL = m("boot-fault-ends-the-opening", "reads the boot catalog when it opens the disc, and a fault in it ends that", (OPENED, OPENED.replace("    return d\n", """    import isocheck
    c = isocheck.Check(d)
    if any("-ELTORITO-" in r or w == "validation entry" for r, w, _ in c.run()):
        raise Refused("the boot catalog has a fault")
    return d
""")))
of("ISO9660-CHK-ELTORITO-028, ISO9660-CHK-VD-028, ISO9660-GRD-ELTORITO-029, ISO9660-GRD-ELTORITO-031, ISO9660-CHK-VD-029", FATAL)
of("ISO9660-GRD-ELTORITO-030", m("short-boot-image", "gives what there is of a boot image that leaves the disc", ('        fails = "the image leaves the disc" if e["offset"] + e["bytes"] > d.n else None\n', "        fails = None\n")))
of("ISO9660-CHK-ELTORITO-032", m("unknown-media-is-none", "takes a media type that there is not for no emulation", ('.get(e["media"], str(e["media"]))', '.get(e["media"], "none")')))


def _others():
    import importlib
    for p in sorted(HERE.glob("mistakes_*.py")):
        importlib.import_module(p.stem)


_others()
