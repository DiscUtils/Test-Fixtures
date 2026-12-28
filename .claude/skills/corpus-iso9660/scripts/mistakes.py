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
    """cases: `VD-001, INV-VD-001`, or an image's name before one."""
    for c in cases.split(","):
        *image, c = c.split()
        OF.setdefault(" ".join([*image, "ISO9660-" + c]), []).extend(names)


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
KNOWN_ID = '            if b[1:6] != b"CD001":\n                if any('
ENDS = "            if b[0] == 255:\n                return out, True, gaps\n"
TOLD = "            out.append((k * SECTOR, b[0], b[6]))\n"
GROUP = "            if last and last.flags & 0x80 and not last.dir and not r.dir and r.id == last.id:\n"
KEEPS = "        return [g for g in out if g[0].dir or not all(r.flags & 4 for r in g)]\n"
WHOLE = "        for r in n.recs:\n            at, left = r.ext + r.xar, r.size\n"
UNITS = "            if not r.fus or not r.gap:\n"
FIRST_UNIT = "            at = r.ext + (r.fus + r.gap if r.xar else 0)\n"
TWO_PLACES = "            if r.xar and r.xar != r.fus:  "
INSIDE = '                if o + k > d.n:\n                    raise ValueError("behind the end of the image")\n'
IS_DIR = "        return bool(self.flags & 2)\n"
ZONE = "    return days * 86400 + h * 3600 + mi * 60 + s - zone * 900, frac * 10000000\n"
OFFSET = ' or not -48 <= struct.unpack("b", b[6:7])[0] <= 56'
NO_DATE = "    if not (1 <= mo <= 12 and 1 <= d <= 31 and h < 24 and mi < 60 and s < 60):\n        return None\n"
RECORD17 = '        o = (self.start + 17) * SECTOR\n'
CHOICE = '        return "rock-ridge" if t["plain"].rr else "joliet" if own else "enhanced" if "enhanced" in t else "plain"\n'
OWN_JOLIET = '        own = "joliet" in t and t["joliet"].root_rec.ext != t["plain"].root_rec.ext   # 7.8.3: the primary tree is no Joliet one\n'
ENHANCED = '                elif t == 2 and v == 2 and "enhanced" not in self.trees:\n'
SIZE = "        return z[4] if z else s[0] if s else sum(r.size for r in n.recs)\n"

# ---- broken descriptors

of("iso9660-inv-block-001-b0 INV-BLOCK-001, iso9660-inv-block-001-b3 INV-BLOCK-001", m("block-size-not-tested", "multiplies by any block size that is recorded", (SIZES, "        if True:\n")))
of("INV-VD-001", m("reads-on-for-a-terminator", "goes on until a sector of type 255, also behind the end of the image", (
    "        while (k + 1) * SECTOR <= self.n and k < start + 16 + 256:\n", "        while True:\n            if k * SECTOR > self.n:\n                raise Endless\n"),
    ("                return out, False, gaps\n            out.append", "                k += 1\n                continue\n            out.append")))
of("INV-VD-002", m("sector-16-is-the-primary", "takes the descriptor at sector 16 for the primary one, whatever its type", (PRIMARY, "        self.pvd = (self.start + 16) * SECTOR\n")))
of("iso9660-inv-vd-003-b0 INV-VD-003", m("sector-16-without-its-identifier", "takes sector 16 for the primary descriptor and does not look at its identifier", (PRIMARY, "        self.pvd = (self.start + 16) * SECTOR\n")))
of("iso9660-inv-vd-003-b1 INV-VD-003", m("types-without-an-identifier", "goes by the type of a descriptor and does not look at its identifier", (KNOWN_ID, '            if b[0] not in (0, 1, 2, 3, 255):\n                if any(')))
of("INV-VD-004", m("primary-of-version-1-only", "looks for a primary descriptor of version 1, and without one shows an empty root", ("        self.nodes[\"/\"], todo = n, [(n, (self.root.ext,))]\n", "        self.nodes[\"/\"], todo = n, [(n, (self.root.ext,))] if self.d.at(self.d.pvd + 6, 1) == b\"\\1\" else []\n")))
of("INV-VD-005", m("ends-at-an-unknown-type", "takes a descriptor of a type that it does not know for the end of the set", (TOLD, "            if 3 < b[0] < 255:\n                return out, True, gaps\n" + TOLD)))
of("INV-VD-006", m("big-endian-half-of-the-primary", "takes the big-endian half of the block size", (BLOCK, "        self.bs = d.be16((d.pvd if kind != \"plain\" else vd) + 130)\n")))
of("INV-VD-007", m("no-record-of-length-0", "takes a root record of length 0 for no record: an empty root", ("        root = Dir(self, r.ext, r.xar, r.size, r, None, \"/\")\n", "        root = Dir(self, r.ext, r.xar, r.size if r.len else 0, r, None, \"/\")\n")))
of("INV-VD-008", m("nothing-behind-the-volume", "cuts a file at the volume space size, without an error", (INSIDE, "                k = min(k, max(0, d.le32(d.pvd + 80) * self.bs - o))\n")))
of("INV-VD-009", m("last-primary", "takes the last primary descriptor of the set", (PRIMARY, PRIMARY.replace("[0]", "[-1]"))))
of("INV-VD-010", m("terminator-of-version-1-only", "takes a terminator of another version for none and reads on", (ENDS, ENDS.replace("b[0] == 255", "b[0] == 255 and b[6] == 1"))))
DATED = "    out.update({k: date17(d.at(d.pvd + o, 17)) for k, o in DATES.items()})\n"
of("INV-VD-011", m("volume-dates-when-it-opens", "makes the volume's dates when it opens the disc, and an impossible one ends that", (OPENED, OPENED.replace("    return d\n", "    for o in DATES.values():\n        b = d.at(d.pvd + o, 17)\n        if b[:16] != b'0' * 16 and date17(b) is None:\n            raise Refused('no date')\n    return d\n"))))
of("INV-ENHANCED-001", m("block-size-of-the-tree's-descriptor", "takes the block size of the descriptor whose tree it shows", (BLOCK, "        self.bs = d.le16(vd + 128)\n")))
of("INV-ENHANCED-002", m("big-endian-half-of-the-enhanced-root", "takes the big-endian half of the root's location", ("        self.root_rec = Rec(d, vd + 156)\n", "        self.root_rec = Rec(d, vd + 156)\n        self.root_rec.ext = self.root_rec.ext_be\n")))
of("INV-ENHANCED-003", m("enhanced-by-the-file-structure-version", "takes a type 2 descriptor for an enhanced one by its file structure version", (ENHANCED, '                elif t == 2 and self.at(o + 881, 1) == b"\\2" and "enhanced" not in self.trees:\n'), ("                    elif not k:\n", '                    elif not k and self.at(o + 881, 1) == b"\\2":\n                        self.trees["enhanced"] = Tree(self, o, "enhanced")\n                    elif not k:\n')))
of("INV-JOLIET-001", m("registered-sequences-only", "takes no descriptor for Joliet whose flags say that its escape sequence is not registered", (SECOND_TREE, SECOND_TREE.rstrip("\n") + " if not self.at(o + 7, 1)[0] & 1 else None\n")))
of("INV-JOLIET-002", m("big-endian-half-of-joliet", "takes the big-endian half of the Joliet descriptor's block size", (BLOCK, "        self.bs = d.be16(vd + 130) if kind == \"joliet\" else d.le16(d.pvd + 128)\n")))
of("INV-JOLIET-003", m("whole-escape-field", "compares the whole field with the three escape sequences", (SECOND_TREE, SECOND_TREE.rstrip("\n") + " if not any(self.at(o + 91, 29)) else None\n")))
of("INV-TREE-001", m("joliet-root-not-compared", "takes a tree for a Joliet one by the descriptor alone", (OWN_JOLIET, '        own = "joliet" in t\n')))

# ---- sessions

of("INV-SESSION-001", m("earlier-session-instead", "shows the session before when the last one has no primary descriptor, and says nothing", (START, START + "        if self.primary_at(self.start) is None:\n            self.start = self.sessions[-1] if self.sessions else 0\n")))
of("INV-SESSION-002", m("steps-by-the-volume-size", "goes from session to session by the volume space size, whatever it is", (START, """        at = 32 if self.primary_at(32) is not None else 0
        while self.primary_at(at) is not None:
            step = -(-self.le32(self.primary_at(at) + 80) // 32) * 32
            if not step:
                raise Endless
            at += step
""" + START)))

# ---- files

of("INV-FILE-001", m("waits-for-the-last-section", "gives a file out when its last section comes", (KEEPS, "        return [g for g in out if (g[0].dir or not all(r.flags & 4 for r in g)) and not g[-1].flags & 0x80]\n")))
JOINED = m("joins-the-next-record", "takes the record behind one with the Multi-extent bit for the next section, whatever it is", (GROUP, "            if last and last.flags & 0x80:\n"))
of("INV-FILE-002", JOINED)
of("INV-FLAGS-002", m("associated-folders-too", "leaves out every record with the Associated File bit, a folder too", (KEEPS, "        return [g for g in out if not all(r.flags & 4 for r in g)]\n")))
of("INV-FILE-003", m("short-files-are-whole", "ends a file where the image ends, without an error", (INSIDE, "")))
of("INV-FILE-004", m("associated-record-by-record", "leaves out each record with the Associated File bit, also one section of a file", ("            if r.fault or r.id in (b\"\\0\", b\"\\1\"):\n                continue\n            last =", "            if r.fault or r.id in (b\"\\0\", b\"\\1\") or r.flags & 4:\n                continue\n            last =")))
of("INV-FLAGS-001", m("any-flag-is-a-folder", "takes a flags byte above 1 for a folder's", (IS_DIR, "        return self.flags & 0x7F > 1\n")))
of("INV-INTERLEAVE-001", m("a-gap-is-interleaved", "takes a file with a gap for an interleaved one, in units of at least one block", (UNITS, "            if not r.gap:\n"), ("                k = min(left, r.fus * self.bs)\n", "                k = min(left, (r.fus or 1) * self.bs)\n"),
                               ("                at, left = at + r.fus + r.gap, left - k\n", "                at, left = at + (r.fus or 1) + r.gap, left - k\n")))
of("INV-INTERLEAVE-002", m("units-behind-the-end", "tests the location and the length alone, and gives what it finds of the units", (INSIDE, "")))
of("INV-XAR-001", m("data-behind-the-attribute-record", "finds the data by the length of the attribute record, not by the units", (FIRST_UNIT, "            at = r.ext + r.xar\n"), (TWO_PLACES, "            if False:")))
of("INV-TIME-001", m("a-bad-zone-drops-the-file", "leaves out a file whose date has an offset without a meaning", ("            if r.fault or r.id in (b\"\\0\", b\"\\1\"):\n                continue\n            last =", "            if r.fault or r.id in (b\"\\0\", b\"\\1\") or not -48 <= struct.unpack(\"b\", r.date[6:7])[0] <= 56:\n                continue\n            last =")))
of("INV-TIME-002", m("dates-by-arithmetic", "counts the days of a month that there is not", (NO_DATE, "    y, mo = y + (mo - 1) // 12, (mo - 1) % 12 + 1\n")))

# ---- broken boot catalogs

FATAL = m("boot-fault-ends-the-opening", "reads the boot catalog when it opens the disc, and a fault in it ends that", (OPENED, OPENED.replace("    return d\n", """    import isocheck
    c = isocheck.Check(d)
    if any(r.startswith("ELTORITO") for r, *_ in c.run()):
        raise Refused("the boot catalog has a fault")
    return d
""")))
of("INV-ELTORITO-001, INV-ELTORITO-002, INV-ELTORITO-003, INV-ELTORITO-005, INV-ELTORITO-009, INV-ELTORITO-010", FATAL)
of("INV-ELTORITO-004", m("short-boot-image", "gives what there is of a boot image that leaves the disc", ('        fails = "the image leaves the disc" if e["offset"] + e["bytes"] > d.n else None\n', "        fails = None\n")))
CHAIN = '                    if e[0] != 0x44:\n                        out["faults"].append((at, "extension"))\n                        break\n'
of("INV-ELTORITO-006", m("extension-by-the-flag-alone", "takes the record behind one with the continuation bit for an extension, whatever its indicator is", (CHAIN, "")))
of("INV-ELTORITO-007", m("unknown-media-is-none", "takes a media type that there is not for no emulation", ('.get(e["media"], str(e["media"]))', '.get(e["media"], "none")')))
of("INV-ELTORITO-008", m("first-slot-though-unused", "takes the first slot of the partition table, whatever its type", ("        if media == 4:", "        if media == 4 and self.at(at + 510, 2) == b\"\\x55\\xaa\":\n            size = sum(struct.unpack(\"<II\", self.at(at + 454, 8))) * 512\n        elif media == 4:")))


def _others():
    import importlib
    for p in sorted(HERE.glob("mistakes_*.py")):
        importlib.import_module(p.stem)


_others()
