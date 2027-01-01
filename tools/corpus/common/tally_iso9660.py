"""ISO 9660's part of the image tally (tally.py): the disc's structures from the bytes of the image, as facts.

It reads the raw image with the catalog's own parser (.claude/skills/corpus-iso9660/scripts/isoread.py: the standards' structures), with nothing from
the build log, a writer or a mount. isocheck.py holds every rule of the catalog; the broken ones are the fact iso9660:check.broken, so the case
rule of an invariant is `iso9660:check.broken~<rule>`.

Facts are a volume dict and one dict for each file or directory of each tree. The tree of the listing (rules.md section 7) has plain paths, another
tree its name in front (`/joliet:/A`); a boot entry is `<0>`, in the order of the catalog. VOCABULARY lists every name; catalog/iso9660/facts.md
is generated from it. A case's own objects are what lies in its folders of the root (own_paths, folders_of). Python 3.9+, standard
library only. Not run by itself."""
import collections
import functools
import json
import re
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(REPO / ".claude" / "skills" / "corpus-iso9660" / "scripts"))
import casebook  # noqa: E402
import isocheck  # noqa: E402
import isoread as ir  # noqa: E402
from isoread import SECTOR  # noqa: E402

CATALOG = "iso9660"
STRUCTS = ("vol", "pvd", "jol", "enh", "seq", "boot", "ses", "pt", "tree", "susp", "area", "check")
VOLUME_PREFIXES = tuple(f"iso9660:{x}." for x in STRUCTS)
WRONG_CHECKSUMS = ("iso9660:boot.sum_wrong",)
MOST_OBJECTS = 100000

VOCABULARY = [("iso9660:" + n, scope, src, meaning) for scope, names in (
    ("volume", [
        ("vol.tail", "computed", "sectors of the image behind the volume space"), ("vol.short", "computed", "sectors of the volume space behind the image's end"), ("vol.objects", "computed", "objects of all trees"), ("vol.refused", "computed", "why a right reader does not open the disc"),
        ("vol.not_shown", "computed", "objects left out of this tally, being too many"),
        ("pvd.sector", "computed", "where the primary descriptor is, from the start of the session"), ("pvd.block", "read", "logical block size"), ("pvd.blocks", "read", "volume space size"),
        ("pvd.root_halves", "computed", "the two byte orders of the location or the length of the root record differ"),
        ("pvd.copies", "computed", "primary descriptors in the sequence"), ("pvd.label", "read", "volume identifier"), ("pvd.label_other", "computed", "it has a character that is no d-character"),
        ("pvd.full", "computed", "the identifier fields filled to the last byte, by offset"), ("pvd.blank", "computed", "those that hold spaces only, by offset"), ("pvd.dates_zero", "computed", "dates of sixteen digits 0"),
        ("pvd.dates_null", "computed", "dates of 17 zero bytes"), ("pvd.zones", "computed", "the offsets from Greenwich of its dates, those not 0"), ("pvd.reserved", "read", "byte 882, when not 0"),
        ("jol.sector", "computed", "where the Joliet descriptor is, from the start of the session"), ("jol.level", "read", "1 to 3, by the escape sequence"), ("jol.label", "read", "its volume identifier"),
        ("jol.label_differs", "computed", "it is not the primary one"), ("jol.root_below", "computed", "its root lies below the primary root"),
        ("enh.sector", "computed", "where the enhanced descriptor is"), ("enh.fsv", "read", "its file structure version"), ("enh.own", "computed", "it has a root of its own"), ("enh.shared", "computed", "it names the primary root"),
        ("seq.types", "computed", "the types of the descriptors in order, with spaces"), ("seq.count", "computed", "descriptors with the terminator"), ("seq.terminators", "computed", "terminators in a row"),
        ("seq.term_reserved", "computed", "a byte behind the terminator's version is not 0"), ("seq.boot_other", "computed", "the sectors of boot records of other systems, from the start of the session"), ("seq.partition", "computed", "a volume partition descriptor"),
        ("seq.udf", "computed", "other volume structure descriptors behind the terminator"),
        ("boot.entries", "computed", "boot entries"), ("boot.headers", "computed", "section headers"), ("boot.final", "computed", "the last header is marked 91"), ("boot.platform", "read", "of the validation entry"), ("boot.id", "read", "its ID string"),
        ("boot.sum_wrong", "computed", "the validation entry's words do not sum to 0"), ("boot.other_platform", "computed", "a section of another platform than the validation entry's"),
        ("boot.empty_header", "computed", "a header that counts no entry"), ("boot.rest", "computed", "data behind the last counted entry"), ("boot.sectors", "computed", "sectors that the catalog's records take"),
        ("boot.file_blocks", "computed", "the boot file's location over its Load RBA"),
        ("ses.count", "computed", "sessions"), ("ses.start", "computed", "the first sector of the last one"), ("ses.gap", "computed", "unused sectors before the last one, beyond the alignment"), ("ses.stale", "computed", "sectors behind 16 of older descriptor sets inside the volume, which name another root"),
        ("ses.boots", "computed", "sessions with an El Torito record, the stale sets too"), ("ses.lost", "computed", "the trees that an earlier session has and the last has not"), ("ses.no_first", "computed", "no descriptor at sector 16 of the image"),
        ("pt.records", "computed", "records of the primary L table"), ("pt.bytes", "read", "path table size"), ("pt.odd", "computed", "a record with an odd identifier length above 1"), ("pt.even", "computed", "one with an even length"),
        ("pt.crosses", "computed", "a record runs over a sector's end"), ("pt.optional", "computed", "an optional copy is recorded"), ("pt.xar", "computed", "a record with an attribute record length"), ("pt.parent_high", "computed", "a parent number above 32767"),
        ("pt.truncated", "computed", "a parent number starts again below the one before it, behind record 65535"),
        ("tree.shown", "computed", "the tree of the listing"), ("tree.names", "computed", "all trees"), ("tree.rr", "computed", "Rock Ridge"), ("tree.other", "computed", "supplementary descriptors with other escape sequences"), ("tree.other_first", "computed", "one stands before the Joliet descriptor"),
        ("tree.root_empty", "computed", "the listing is empty"), ("tree.block_differs", "computed", "the Joliet descriptor has another logical block size than the primary one"), ("tree.other_full", "computed", "the listing is empty, another tree is not"),
        ("susp.skip", "read", "LEN_SKP"), ("susp.at", "computed", "where SP is in the root's field"), ("susp.er", "read", "the extensions of the ER entries, in order"), ("susp.er_count", "computed", "how many"), ("susp.er_place", "computed", "which of them, from 1, is that of Rock Ridge"), ("susp.er_other", "computed", "ER entries, and none of Rock Ridge"),
        ("susp.packed", "computed", "the most continuation areas in one block"), ("susp.xa", "computed", "the disc says CD-XA001"),
        ("area.mbr", "computed", "an MBR in the system area"), ("area.second_set", "computed", "a second descriptor set at the start of a partition"),
        ("check.broken", "computed", "the cases whose rule the disc breaks"), ("check.where", "computed", "each with its place, at most 60"),
    ]),
    ("object", [
        ("entry.tree", "computed", "plain, rock-ridge, joliet or enhanced"), ("entry.type", "computed", "file, dir, symlink, ..."), ("entry.level", "computed", "folders above it, the root's children 1"), ("entry.only_here", "computed", "no other tree has a file of this content or, for a folder, one of the files below it"),
        ("entry.missing", "computed", "an object of another tree that the listing's tree has not"),
        ("rec.", "read", "a field of its first record: len, xar, flags, unit, gap, volume, loc, size"), ("rec.hidden", "read", "the Existence bit"), ("rec.odd", "computed", "its length is odd"), ("rec.assoc", "read", "Associated File"), ("rec.record", "read", "Record"), ("rec.protection", "read", "Protection"),
        ("rec.before_twin", "computed", "the ordinary file of its identifier follows"), ("rec.unknown_su", "computed", "bytes in its system use field on a disc without SUSP"), ("rec.crosses_block", "computed", "it lies over a logical block's end"),
        ("rec.in_sector", "computed", "its extent does not begin a sector"), ("rec.halves", "computed", "the two byte orders of its location or its length differ"), ("rec.path", "computed", "the sum of the identifiers of its path and the number of directories"),
        ("dir.bytes", "read", "its length"), ("dir.empty", "computed", "only '.' and '..'"), ("dir.unsorted", "computed", "a record stands before one whose name comes first"), ("dir.old_bytes", "computed", "bytes behind the last record of a sector are not 0"), ("dir.entries", "computed", "records behind these"), ("dir.gap", "computed", "a sector with a zero tail, and a record in the next"), ("dir.exact", "computed", "a record ends with its sector, and one follows"),
        ("dir.below_parent", "computed", "it lies below its parent (a relocated one: the parent in the listing)"), ("dir.up_self", "computed", "below the root, '..' names the directory itself"), ("dir.xar", "computed", "its attribute record length"),
        ("dir.dot_nm", "computed", "'.' and '..' have NM with CURRENT and PARENT"), ("dir.alike", "computed", "its record in the parent and its '.' have the same PX"), ("dir.up_other", "computed", "the PX of '..' is not the parent's, but its parent's"),
        ("dir.holds_re", "computed", "relocated directories lie in it"), ("dir.ordinary", "computed", "beside them other objects"), ("dir.re", "computed", "its own record has RE"), ("dir.moved", "computed", "it is a relocated one"),
        ("file.empty", "computed", "no byte"), ("file.sections", "computed", "sections"), ("file.bytes", "computed", "the sum of the data lengths"), ("file.tail_set", "computed", "a byte behind its end in the last block is not 0"),
        ("file.loc", "computed", "of an empty one: zero, beyond, dir (its folder's extent) or data (where another file starts)"), ("file.empty_twin", "computed", "another empty file has this location"),
        ("file.shares", "computed", "another name has its extent: same (length) or other"), ("file.below_dir", "computed", "it lies below its directory"), ("file.reversed", "computed", "it lies below the file recorded before it"),
        ("file.partial", "computed", "a section before the last is no whole number of blocks"), ("file.apart", "computed", "sections with a gap between"), ("file.sum_past", "computed", "its first location plus its whole size lies behind the volume, which its sections do not"), ("file.backward", "computed", "a section lies below the one before"),
        ("file.repeats", "computed", "two of its sections name one extent"), ("file.section_shared", "computed", "a section is one of another file too"), ("file.empty_section", "computed", "first, middle, final: the sections without a byte"),
        ("file.over_sector", "computed", "its records lie in two sectors"), ("file.rr_same", "computed", "every section's record has the same entries"), ("file.rr_differ", "computed", "they differ"), ("file.over_4g", "computed", "it lies past byte 2^32"),
        ("file.xars", "computed", "the attribute record lengths of its sections"), ("file.units", "computed", "unit and gap of each section"),
        ("il.gap", "computed", "an interleaved section"), ("il.back_to_back", "computed", "a unit and no gap"), ("il.gap_file", "computed", "another file lies in the gaps"), ("il.last_part", "computed", "the last unit is not full"), ("il.wide", "computed", "units of several blocks"),
        ("il.xar", "computed", "with an attribute record"), ("il.differs", "computed", "the sections differ in unit and gap"),
        ("name.id", "read", "the identifier"), ("name.len", "read", "its bytes"), ("name.chars", "computed", "characters without the version, its separator and a file's last dot"), ("name.version", "computed", "the number behind ;"), ("name.no_version", "computed", "a file without one"), ("name.semi_end", "computed", "it ends in ;"),
        ("name.empty_ext", "computed", "NAME.;1"), ("name.empty_name", "computed", ".EXT;1"), ("name.level1", "computed", "at most 8 and 3 d-characters"), ("name.pair_chars", "computed", "characters of name and extension"), ("name.dot_end", "computed", "it ends in a dot, before the version or without one"),
        ("name.lower", "computed", "a lower-case letter"), ("name.punctuation", "computed", "an ASCII character that is no letter, digit, _, separator"), ("name.relaxed", "computed", "a character that is no d-character or separator, ASCII"), ("name.high", "computed", "a byte above 7F"), ("name.dots", "computed", "dots before the version"), ("name.semicolon", "computed", "a ; that is no version separator"),
        ("name.dot", "computed", "a dot"), ("name.versions", "computed", "another version of it is there"), ("name.versions_down", "computed", "the next record is a lower version of it"), ("name.case_twin", "computed", "another name differs in case only"), ("name.shown_twin", "computed", "another object is shown with the same name"),
        ("name.nonascii", "computed", "a character above 7F"), ("name.odd_bytes", "computed", "a Joliet identifier of an odd number of bytes"), ("name.odd_units", "computed", "bytes 00 2E 2F 3B 5C or the unit FEFF in such characters"), ("name.pair", "computed", "a surrogate pair"), ("name.lone", "computed", "half a pair"), ("name.utf8", "computed", "bytes in UTF-8"),
        ("date.year", "read", "the year"), ("date.zone", "read", "quarters of an hour from Greenwich"), ("date.zero", "computed", "all seven bytes 0"), ("date.impossible", "computed", "no calendar has it"),
        ("xarec.", "read", "a field of the extended attribute record: owner, permissions, created, modified"), ("xarec.differs", "computed", "its dates are not the record's"),
        ("sue.sigs", "computed", "the signatures of its entries"), ("sue.areas", "computed", "continuation areas"), ("sue.after_ce", "computed", "an entry follows CE in its area"), ("sue.ce_st", "computed", "ST follows CE"), ("sue.st_tail", "computed", "bytes behind ST that are not 0"), ("sue.no_st", "computed", "no ST ends it"),
        ("sue.before_dir", "computed", "a continuation area below its directory"), ("sue.ends_block", "computed", "an area ends with a block"), ("sue.crosses_block", "computed", "one runs over a block's end"), ("sue.far_offset", "computed", "an offset of a block or more"), ("sue.offset", "computed", "the first area's offset"),
        ("sue.unknown_version", "computed", "an entry of a signature that SUSP and RRIP do not know, with a version that is not 1"), ("sue.unknown_ext", "computed", "an entry that ES gives to an unknown extension"), ("sue.skip_differs", "computed", "its field does not begin as LEN_SKP says"), ("sue.pd_between", "computed", "PD between entries"),
        ("sue.er_order", "computed", "the extensions of its ER entries"),
        ("px.", "read", "a field of PX: len, mode (octal digits), links, uid, gid, serial"), ("px.special", "computed", "set-uid, set-gid or sticky"), ("px.none", "computed", "no permission bit"), ("px.twice", "computed", "two PX entries in one record"), ("px.missing", "computed", "a record of a Rock Ridge tree without PX"), ("px.hard_link", "computed", "another record has its extent, and the link count is above 1"),
        ("pn.high", "read", "Dev_t High"), ("pn.low", "read", "Dev_t Low"), ("pn.first", "computed", "PN before PX"), ("pn.wide", "computed", "a minor above 255"),
        ("tf.flags", "read", "the flags, all entries together"), ("tf.names", "computed", "the stamps"), ("tf.entries", "computed", "TF entries"), ("tf.long", "read", "LONG_FORM"), ("tf.differs", "computed", "a stamp is not the record's date"), ("tf.years", "computed", "past or far: before 1970, after 2038"),
        ("tf.odd_year", "computed", "before 1900 or after 2155"), ("tf.zones", "computed", "offsets that are not 0"), ("tf.zero", "computed", "stamps not specified"),
        ("nm.entries", "computed", "NM entries that name"), ("nm.open_end", "computed", "the last one says that the name goes on"), ("nm.len", "computed", "bytes of the name"), ("nm.none", "computed", "a record without NM in a Rock Ridge tree"), ("nm.differs", "computed", "the name is not the identifier's"), ("nm.high", "computed", "a byte above 7F"), ("nm.not_utf8", "computed", "it is no UTF-8"),
        ("nm.area", "computed", "a piece lies in a continuation area"), ("nm.space", "computed", "a space"), ("nm.dots", "computed", "more than one dot"), ("nm.dot_end", "computed", "a dot at the end"), ("nm.version_end", "computed", ";1 at the end"), ("nm.case_twin", "computed", "another name differs in case only"),
        ("rr.omits", "computed", "the RR entry lacks the bit of an entry that is there"),
        ("sl.entries", "computed", "SL entries"), ("sl.components", "computed", "components"), ("sl.root", "computed", "the first is the root"), ("sl.root_alone", "computed", "and the only one"), ("sl.root_inside", "computed", "a later one has the ROOT flag"), ("sl.current", "computed", "a '.'"), ("sl.parent", "computed", "a '..'"),
        ("sl.blank", "computed", "an empty component without a flag"), ("sl.goes_on", "computed", "a component over two records"), ("sl.new_entry", "computed", "a new entry begins with a component"), ("sl.high", "computed", "a byte above 7F"), ("sl.area", "computed", "an SL in a continuation area"),
        ("sl.on_file", "computed", "SL on a regular file"),
        ("rel.placeholder", "computed", "a CL record"), ("rel.pl", "computed", "its '..' names the first parent"), ("rel.px_differs", "computed", "the placeholder's PX and that of the record with RE are not that of its '.'"), ("rel.twin", "computed", "another relocated directory has this name"),
        ("rel.inside", "computed", "another CL lies in it or below it"), ("rel.sectors", "computed", "its sectors"),
        ("sf.depth", "read", "table depth"), ("sf.size", "read", "virtual size"),
        ("zf.version", "read", "of the entry"), ("zf.sig", "read", "ZF or Z2"), ("zf.algorithm", "read", "two characters"), ("zf.log2", "read", "of the block size"), ("zf.size", "read", "uncompressed size"), ("zf.blocks", "computed", "blocks"), ("zf.partial", "computed", "the last is not full"),
        ("zf.zero_blocks", "computed", "blocks without a stored byte"), ("zf.zero_last", "computed", "the last one is one"), ("zf.long_block", "computed", "a stored block longer than the block size"), ("zf.whole_block", "computed", "one of just the block size"), ("zf.longer", "computed", "the stored file is longer than the size"),
        ("zf.magic_only", "computed", "the content begins with the zisofs magic, without an entry"),
        ("be.", "read", "a boot entry's field: kind (default, section, direct), indicator, media, segment, system, count, lba, platform, extensions, bytes"), ("be.odd_indicator", "computed", "neither 88 nor 00"), ("be.driver", "computed", "bit 6 or 7 of a section entry's media type"),
        ("be.partial", "computed", "the count is no multiple of 4"), ("be.count_short", "computed", "the file there is longer"), ("be.file_short", "computed", "the file there is shorter than the diskette"), ("be.unlisted", "computed", "no record names its sector"), ("be.shared", "computed", "another entry has its Load RBA"),
        ("be.between", "computed", "a bootable section entry on each side"), ("be.past", "computed", "it lies behind the volume space"), ("be.partition", "computed", "the type of the MBR's one partition"),
    ])) for n, src, meaning in names]
D = re.compile(r"[A-Z0-9_]*$")


def start_of(path):
    """The first block of the session to read, where the design's mount options name it (sbsector): the disc no longer tells it. None: the last one is found."""
    m = re.match(r"(iso9660-[a-z0-9-]*?)(?:-img0)?(?:\.\w+)*$", Path(path).name)
    p = REPO / "catalog" / "iso9660" / "designs" / f"{m[1]}.json" if m else None
    if p and p.is_file():
        for o in json.loads(p.read_text(encoding="utf-8")).get("configuration", {}).get("mount") or []:
            if o.startswith("sbsector="):
                return int(o[9:])
    return None


def facts(path, start=None):
    return Facts(ir.Disc(str(path), start_of(path) if start is None else start)).all()


@functools.lru_cache
def _old_names():
    """{case: [the names that it had when its images were built]}, its own before those merged into it; the names of broken forms have no folder."""
    out = collections.defaultdict(list)
    for r in sorted(casebook.names(REPO / "catalog" / "iso9660"), key=lambda r: r["reason"].startswith("merged")):
        if r["new"] not in ("", "-") and "-INV-" not in r["old"]:
            out[r["new"]].append(r["old"])
    return out


def folders_of(cid):
    """The folders in the root that a case's objects may lie in: by the name, without the target and the dashes, that the case had when the
    disc was made, else by its own. A name that is no case's is a folder's already."""
    return list(dict.fromkeys(x.replace("ISO9660-", "").replace("-", "") for x in _old_names().get(cid) or [cid]))


def folder_of(cid):
    return folders_of(cid)[0]


def own_paths(cid, objects):
    f = "|".join(folders_of(cid))
    at = re.compile(rf"(?:/\w[\w-]*:)?/(?:{f})(/|$)", re.I)
    return {x["path"] for x in objects if at.match(x["path"])}


def b32(b, o):
    return struct.unpack("<I", b[o:o + 4])[0]


class Facts:
    def __init__(self, d):
        self.d, self.vol, self.objects = d, {}, []

    def put(self, to, name, x):
        """A fact, left out when it does not hold; a number stays, a 0 too."""
        if x is None or x is False or isinstance(x, (str, list, dict)) and not x:
            return
        to["iso9660:" + name] = x

    def all(self):
        d = self.d
        P = lambda n, x: self.put(self.vol, n, x)  # noqa: E731
        broken = isocheck.check(d)
        # A CE whose block lies inside the image and whose area runs past it is the length's break (GRD-SUSP-030); isocheck names both GRD-SUSP-024.
        if d.pvd is not None:
            bs = d.le16(d.pvd + 128) or 2048
            long_ce = {x for c, x, y in broken if c == "ISO9660-GRD-SUSP-024" and y.startswith("block ") and int(y.split()[1]) * bs < d.n}
            broken = [("ISO9660-GRD-SUSP-030" if c == "ISO9660-GRD-SUSP-024" and x in long_ce else c, x, y) for c, x, y in broken]
        P("check.broken", sorted({r for r, _, _ in broken}))
        P("check.where", [" ".join(x).encode("utf-8", "backslashreplace").decode() for x in broken[:60]])
        P("vol.refused", d.refusal)
        self.sequence(P)
        if d.pvd is not None:
            self.listed = {}
            for t in d.trees.values():
                self.tree(t)
            self.across()
            self.volume(P)
            self.boot(P)
        P("vol.objects", len(self.objects))
        if len(self.objects) > MOST_OBJECTS:
            P("vol.not_shown", len(self.objects) - MOST_OBJECTS)
            del self.objects[MOST_OBJECTS:]
        return {"volume": self.vol, "objects": self.objects, "errors": []}

    # ---- the volume
    def sequence(self, P):
        d, at = self.d, lambda o: o // SECTOR - self.d.start  # noqa: E731
        types = [t for _, t, _ in d.vds]
        P("seq.types", " ".join(map(str, types)))
        P("seq.count", len(types))
        P("seq.partition", 3 in types)
        P("ses.count", len(d.sessions))
        P("ses.start", d.start)
        P("ses.no_first", d.primary_at(0) is None)
        P("seq.boot_other", [at(o) for o, t, _ in d.vds if t == 0 and d.at(o + 7, 32).rstrip(b"\0") != b"EL TORITO SPECIFICATION"])
        if d.terminated:
            o = d.vds[-1][0]
            n = 1
            while d.at(o + n * SECTOR, 7) == b"\xffCD001\1":
                n += 1
            P("seq.terminators", n)
            P("seq.term_reserved", any(d.at(o + 7, SECTOR - 7)))
            P("seq.udf", [d.at(o + k * SECTOR + 1, 5).decode("latin1") for k in range(1, 5) if d.at(o + k * SECTOR + 1, 5) in (b"BEA01", b"NSR02", b"NSR03", b"TEA01")])
        m = d.at(446, 66)
        P("area.mbr", m[64:] == b"\x55\xaa" and any(m[k * 16 + 4] for k in range(4)))
        if m[64:] == b"\x55\xaa":
            starts = [b32(m, k * 16 + 8) for k in range(4) if m[k * 16 + 4]]
            P("area.second_set", any(s and s % 4 == 0 and d.primary_at(s // 4) is not None for s in starts))

    def volume(self, P):
        d, o, t = self.d, self.d.pvd, self.d.trees["plain"]
        bs, blocks = d.le16(o + 128), d.le32(o + 80)
        P("pvd.sector", o // SECTOR - d.start)
        P("pvd.block", bs)
        P("pvd.blocks", blocks)
        P("vol.tail", max(0, d.n // SECTOR - blocks * bs // SECTOR) if not d.start else 0)
        P("vol.short", max(0, blocks * bs // SECTOR - d.n // SECTOR) if not d.start else 0)
        P("pvd.root_halves", any(d.at(o + 156 + x, 4) != d.at(o + 160 + x, 4)[::-1] for x in (2, 10)))
        P("pvd.copies", len(d.primaries))
        label = d.at(o + 40, 32)
        P("pvd.label", label.rstrip(b" \0").decode("utf-8", "backslashreplace"))
        P("pvd.label_other", not D.match(label.rstrip(b" ").decode("latin1")))
        fields = ((8, 32), (40, 32), (190, 128), (318, 128), (446, 128), (574, 128), (702, 37), (739, 37), (776, 37))
        P("pvd.full", [a for a, n in fields if d.at(o + a + n - 1, 1) not in (b" ", b"\0")])
        P("pvd.blank", [a for a, n in fields if d.at(o + a, n) == b" " * n])
        dates = [d.at(o + a, 17) for a in (813, 830, 847, 864)]
        P("pvd.dates_zero", sum(x == b"0" * 16 + b"\0" for x in dates) or None)
        P("pvd.dates_null", sum(x == bytes(17) for x in dates) or None)
        P("pvd.zones", sorted({struct.unpack("b", x[16:])[0] for x in dates if x[16] and x[:16].isdigit()}))
        P("pvd.reserved", d.at(o + 882, 1)[0] or None)
        names = list(d.trees) + (["rock-ridge"] if t.rr else [])
        P("tree.names", names)
        P("tree.shown", d.tree_name())
        P("tree.rr", t.rr)
        P("tree.other", len(d.other) or None)
        j, e = d.trees.get("joliet"), d.trees.get("enhanced")
        P("tree.other_first", bool(j and any(x < j.vd for x in d.other)))
        if j:
            P("jol.sector", j.vd // SECTOR - d.start)
            P("jol.level", d.joliet_level)
            P("tree.block_differs", d.le16(j.vd + 128) != bs)
            lj = d.at(j.vd + 40, 32).decode("utf-16-be", "replace").rstrip(" \0")
            P("jol.label", lj)
            P("jol.label_differs", lj != label.rstrip(b" \0").decode("latin1"))
            P("jol.root_below", j.root_rec.ext < t.root_rec.ext)
        if e:
            P("enh.sector", e.vd // SECTOR - d.start)
            P("enh.fsv", d.at(e.vd + 881, 1)[0])
            P("enh.own", e.root_rec.ext != t.root_rec.ext)
            P("enh.shared", e.root_rec.ext == t.root_rec.ext)
        shown = self.listed[d.tree("plain" if not t.rr and d.tree_name() == "plain" else d.tree_name()).kind]
        P("tree.root_empty", len(shown) == 1)
        P("tree.other_full", len(shown) == 1 and any(len(x) > 1 for x in self.listed.values()))
        if t.sp is not None:
            P("susp.skip", t.skip)
            P("susp.at", t.sp)
            P("susp.er", [x.decode("latin1") for x in t.er])
            P("susp.er_count", len(t.er))
            P("susp.er_place", next((k for k, x in enumerate(t.er, 1) if x in ir.RRIP), 0))
            P("susp.er_other", bool(t.er) and not t.rr)
        P("susp.xa", d.at(o + 1024, 8) == b"CD-XA001")
        packed = collections.defaultdict(set)
        for f in t.dirs:
            for r in f.recs:
                for a, b in r.areas[1:] if not r.fault else ():
                    packed[a // max(bs, 1)].add(a)
        P("susp.packed", max(map(len, packed.values()), default=None))
        x = d.path_table(o, "L")
        if x:
            recs = x[0]
            P("pt.records", len(recs))
            P("pt.bytes", d.le32(o + 132))
            P("pt.odd", any(len(r[1]) % 2 for r in recs[1:]))
            P("pt.even", any(len(r[1]) % 2 == 0 for r in recs))
            P("pt.crosses", any(r[5] // SECTOR != (r[5] + 7 + len(r[1])) // SECTOR for r in recs))
            P("pt.xar", any(r[2] for r in recs))
            P("pt.parent_high", any(r[4] > 32767 for r in recs))
            P("pt.truncated", len(recs) > 65535 and any(b[4] < a[4] for a, b in zip(recs, recs[1:])))
        P("pt.optional", d.path_table(o, "L2") is not None or d.path_table(o, "M2") is not None)
        self.sessions(P, bs, blocks)

    def sessions(self, P, bs, blocks):
        d = self.d
        if len(d.sessions) > 1:
            before = d.sessions[-2]
            p = d.primary_at(before)
            end = d.le32(p + 80) * d.le16(p + 128) // SECTOR
            if end <= before:
                end += before
            P("ses.gap", max(0, d.start - end - 32) or None)
        stale = [s for s in range(1, min(blocks * bs // SECTOR, 1 << 16)) if d.at((s + 16) * SECTOR, 6) == b"\1CD001" and d.at((s + 15) * SECTOR + 1, 5) != b"CD001"] if not d.start else []
        stale = [s for s in stale if d.le32((s + 16) * SECTOR + 158) != d.le32(d.pvd + 158)]   # another root: a fresh image of xorriso has a second set for the one tree
        P("ses.stale", stale)
        sets = sorted({*d.sessions, *(s for s in stale if d.primary_at(s) != d.pvd)})
        P("ses.boots", sum(d.at((s + 17) * SECTOR, 31)[7:30] == b"EL TORITO SPECIFICATION" for s in sets) or None)
        lost = set()
        for s in sets:
            if s != d.start:
                old = ir.Disc(d.path, s)
                lost |= ({*old.trees} | ({"rock-ridge"} if old.trees.get("plain") and old.trees["plain"].rr else set())) - ({*d.trees} | ({"rock-ridge"} if d.trees["plain"].rr else set()))
        P("ses.lost", sorted(lost))

    # ---- the objects of a tree
    def tree(self, t):
        d = self.d
        shown = t.kind == d.tree_name() or t.kind == "plain" and t.rr
        lead, kind = "" if shown else f"/{t.kind}:", "rock-ridge" if t.rr and t.kind == "plain" else t.kind
        self.listed[t.kind] = t.listing()
        starts = collections.defaultdict(list)                 # extent -> the files that have it
        for n in t.listing().values():
            for r in n.recs:
                if n.path != "/":
                    starts[r.ext].append((n, r))
        self.starts = starts
        seen = set()
        for n in t.listing().values():
            seen.update(id(r) for r in n.recs)
            self.node(t, n, lead, kind)
        left = set(t.listing())
        for f in t.dirs:                                       # what the listing leaves out: associated files, relocated directories where they lie
            for r in f.recs:
                if not r.fault and r.id not in (b"\0", b"\1") and id(r) not in seen:
                    p = f.path.rstrip("/") + "/" + t.shown(r)
                    p = p if p not in left else f"{p}<{r.ext}>"   # an associated file has its file's name; xorriso gives relocated directories of one name one identifier
                    left.add(p)
                    n = ir.Node(p, t.shown(r), [r], t.by_ext.get(r.ext) if r.dir else None, f)
                    self.node(t, n, lead, kind)

    def node(self, t, n, lead, kind):
        d, r, a = self.d, n.recs[0], t.attributes(n)
        path = lead + n.path
        x = {"path": ir.text(path.encode("utf-8", "surrogateescape")) if not ir.has_lone(path) else path.encode("utf-8", "backslashreplace").decode()}
        self.objects.append(x)
        P = lambda k, v: self.put(x, k, v)  # noqa: E731
        P("entry.tree", kind)
        P("entry.type", a["type"])
        P("entry.level", 0 if n.path == "/" else n.path.count("/"))
        P("entry.mtime", ir.iso(a["mtime"]) if a["mtime"] else None)
        P("entry.target", ir.text(a["target"]) if a["target"] is not None else None)
        P("entry.device", a["rdev"])
        P("entry.error", n.error)
        if a["type"] == "file" and not n.error:
            P("entry.size", t.size(n))
        if n.dir:
            self.directory(t, n, P)
        if n.path == "/":
            self.uses(t, n, n.dir.own() if n.dir else None, P, a)
            return
        for k, v in (("len", r.len), ("xar", r.xar), ("flags", r.flags), ("unit", r.fus), ("gap", r.gap), ("volume", r.vsn), ("loc", r.ext), ("size", r.size)):
            P("rec." + k, v)
        for bit, k in ((1, "hidden"), (4, "assoc"), (8, "record"), (16, "protection")):
            P("rec." + k, bool(r.flags & bit))
        P("rec.odd", r.len % 2 == 1)
        f = n.holder
        if r.flags & 4 and r in f.recs:
            k = f.recs.index(r)
            P("rec.before_twin", k + 1 < len(f.recs) and f.recs[k + 1].id == r.id)
        P("rec.unknown_su", t.sp is None and r.end > r.su and any(d.at(r.su, r.end - r.su)))
        P("rec.crosses_block", r.o // t.bs != (r.end - 1) // t.bs)
        P("rec.in_sector", bool(r.ext * t.bs % SECTOR))
        P("rec.halves", any(d.at(r.o + x, 4) != d.at(r.o + x + 4, 4)[::-1] for x in (2, 10)))
        k, up = len(r.id), f                                   # ECMA-119 6.8.2.1: the identifiers and one for each directory
        while up and up.parent:
            k, up = k + len(up.rec.id) + 1, up.parent
        P("rec.path", k)
        P("date.zero", not any(r.date))
        P("date.impossible", any(r.date) and ir.date7(r.date) is None)
        if any(r.date):
            P("date.year", 1900 + r.date[0])
            P("date.zone", struct.unpack("b", r.date[6:])[0])
        self.name(t, n, r, f, P)
        if not r.dir:
            self.file(t, n, f, P, a)
        if r.xar:
            b = d.at(r.ext * t.bs, 250)
            P("xarec.owner", b32(b, 0))
            P("xarec.permissions", struct.unpack(">H", b[8:10])[0])
            P("xarec.created", b[10:26].decode("latin1") if b[10:26].isdigit() else None)
            P("xarec.modified", b[27:43].decode("latin1") if b[27:43].isdigit() else None)
            P("xarec.differs", any(ir.date17(b[k:k + 17]) not in (None, ir.date7(r.date)) for k in (10, 27)))
        self.uses(t, n, r, P, a)

    def directory(self, t, n, P):
        f, d = n.dir, self.d
        P("dir.bytes", f.size)
        P("dir.empty", len(f.recs) == 2)
        P("dir.entries", max(0, len(f.recs) - 2))
        ends = [o for o in f.ends if o < f.recs[-1].o] if f.recs else []
        P("dir.gap", any(o % SECTOR for o in ends))
        P("dir.exact", any(o % SECTOR == 0 for o in ends))
        P("dir.xar", f.xar)
        plain = [x.id.partition(b";")[0] for x in f.recs[2:] if not x.fault and not x.first("RE")] if t.kind == "plain" else []
        P("dir.unsorted", any(x > y for x, y in zip(plain, plain[1:])))
        used = {}
        for x in f.recs:
            used[x.o // SECTOR] = x.end
        P("dir.old_bytes", not f.faults and any(any(d.at(b, (k + 1) * SECTOR - b)) for k, b in used.items() if b <= (k + 1) * SECTOR))
        up, own = f.up(), f.own()
        if f.parent:
            P("dir.below_parent", f.ext < (n.holder if n.placeholder else f.parent).ext)
            P("dir.up_self", bool(up and up.ext == f.ext))
        if t.rr:
            P("dir.dot_nm", bool(own and up and any(e.b[4] & 2 for e in own.every("NM")) and any(e.b[4] & 4 for e in up.every("NM"))))
            px = lambda r: (r.first("PX").b if r and r.first("PX") else None)  # noqa: E731
            if f.parent:
                P("dir.alike", px(own) is not None and px(own) == px(f.rec))
                g = f.parent.parent
                P("dir.up_other", bool(up and g and px(up) and px(up) != px(f.parent.own()) and px(up) == px(g.own())))
                P("dir.re", bool(f.rec.first("RE")))
            moved = [r for r in f.recs if not r.fault and r.first("RE")]
            P("dir.holds_re", len(moved) or None)
            P("dir.ordinary", bool(moved) and len(f.recs) - 2 > len(moved))
            P("dir.moved", bool(n.placeholder))

    def name(self, t, n, r, f, P):
        i, s = r.id, t.recorded(r)
        P("name.id", ir.text(i) if t.kind != "joliet" else s.encode("utf-8", "backslashreplace").decode())
        P("name.len", len(i))
        base, sep, v = s.rpartition(";")
        version = int(v) if sep and v.isdigit() and v.isascii() and not r.dir else None
        base = base if version is not None else s
        P("name.version", version)
        P("name.no_version", version is None and not r.dir)
        P("name.semi_end", s.endswith(";"))
        P("name.chars", len(base.encode("utf-16-le", "surrogatepass")) // 2 - (not r.dir and "." in base))
        P("name.dot_end", base.endswith("."))
        P("name.dot", "." in base)
        head, dot, ext = base.partition(".")
        P("name.empty_ext", bool(head and dot and not ext and version is not None))
        P("name.empty_name", bool(not head and ext and version is not None))
        P("name.level1", bool(dot and D.match(head) and D.match(ext) and 0 < len(head) <= 8 and len(ext) <= 3 and version == 1))
        P("name.pair_chars", len(head) + len(ext))
        P("name.lower", any("a" <= c <= "z" for c in s))
        P("name.punctuation", any(c < "\x7f" and not re.match(r"[A-Za-z0-9_.;]", c) for c in s))
        P("name.relaxed", any(c < "\x7f" and not re.match(r"[A-Z0-9_.;]", c) for c in s))
        P("name.high", t.kind != "joliet" and any(c > 0x7F for c in i))
        P("name.dots", base.count("."))
        P("name.semicolon", ";" in base)
        others = [x for x in f.recs if not x.fault and x.id not in (b"\0", b"\1", r.id)] if len(f.recs) < 700 else []
        if t.kind != "joliet" and others:
            cut = lambda y: y.rpartition(b";")[0] or y  # noqa: E731
            P("name.versions", version is not None and any(cut(x.id) == cut(i) and b";" in x.id for x in others))
            after = f.recs[f.recs.index(r) + 1:][:1] if r in f.recs else []
            low = after[0].id.rpartition(b";") if after and not after[0].fault else (b"", b"", b"")
            P("name.versions_down", bool(version is not None and low[1] and low[0] == cut(i) and low[2].isdigit() and int(low[2]) < version))
            P("name.case_twin", any(x.id.lower() == i.lower() for x in others))
            P("name.shown_twin", any(t.shown(x) == t.shown(r) and x.id != i for x in others) and not t.rr)
        P("name.odd_bytes", t.kind == "joliet" and len(i) % 2 == 1)
        if t.kind == "joliet" and len(i) % 2 == 0:
            u = struct.unpack(f">{len(i) // 2}H", i)
            P("name.nonascii", any(c > 0x7F for c in u))
            P("name.odd_units", sorted({f"{b:02x}" for c in u if c > 0x7F for b in (c >> 8, c & 255) if b in (0, 0x2E, 0x2F, 0x3B, 0x5C)} | ({"feff"} if 0xFEFF in u else set())))
            pairs = sum(0xD800 <= a < 0xDC00 and 0xDC00 <= b < 0xE000 for a, b in zip(u, u[1:]))
            P("name.pair", bool(pairs))
            P("name.lone", sum(0xD800 <= c < 0xE000 for c in u) > 2 * pairs)
            P("name.utf8", len(base.encode("utf-8", "surrogatepass")))

    def file(self, t, n, f, P, a):
        d, bs, rs = self.d, t.bs, n.recs
        total = sum(r.size for r in rs)
        P("file.bytes", total)
        P("file.sections", len(rs))
        P("file.empty", total == 0 and a["type"] == "file")
        r = rs[0]
        others = lambda x: [(m, q) for m, q in self.starts.get(x.ext, ()) if m is not n]  # noqa: E731
        if total == 0:
            there = others(r)
            P("file.loc", "zero" if r.ext == 0 else "beyond" if r.ext * bs >= min(d.n, d.le32(d.pvd + 80) * bs) else "dir" if r.ext == f.ext else "data" if any(q.size and not q.dir for _, q in there) else None)
            P("file.empty_twin", any(not q.size for _, q in there))
        else:
            same = [q for m, q in others(r) if q.size and not q.dir]
            P("file.shares", "same" if any(q.size == r.size for q in same) else "other" if same else None)
            P("file.below_dir", r.ext < f.ext)
            k = f.recs.index(r) if r in f.recs else 0
            P("file.reversed", k > 0 and not f.recs[k - 1].dir and f.recs[k - 1].size > 0 and f.recs[k - 1].id not in (b"\0", b"\1") and r.ext < f.recs[k - 1].ext)
            o, ln = ([*t.pieces(n)] or [(0, 0)])[-1]
            P("file.tail_set", bool((o + ln) % bs) and any(d.at(o + ln, bs - (o + ln) % bs)))
            P("file.over_4g", r.ext * bs >= 1 << 32)
        if len(rs) > 1:
            some = [q for q in rs if q.size]
            P("file.partial", any(q.size % bs for q in rs[:-1]))
            ends = [(q.ext + q.xar + -(-q.size // bs), w.ext) for q, w in zip(some, some[1:])]
            P("file.apart", any(x != y for x, y in ends))
            P("file.backward", any(w.ext < q.ext for q, w in zip(some, some[1:])))
            top = d.le32(d.pvd + 80)
            P("file.sum_past", rs[0].ext + -(-total // bs) > top >= max(q.ext + -(-q.size // bs) for q in rs))
            P("file.repeats", len({q.ext for q in some}) < len(some))
            P("file.section_shared", any(q2.size for q in some for _, q2 in others(q)))
            P("file.empty_section", [w for w, q in (("first", rs[0]), ("final", rs[-1])) if not q.size] + (["middle"] if any(not q.size for q in rs[1:-1]) else []))
            P("file.over_sector", len({q.o // SECTOR for q in rs}) > 1)
            sets = {tuple(e.b for e in q.entries if e.sig not in ("CE", "PD")) for q in rs}
            P("file.rr_same", t.rr and len(sets) == 1)
            P("file.rr_differ", t.rr and len(sets) > 1)
            P("file.xars", sorted({q.xar for q in rs} - {0}))
            P("file.units", sorted({f"{q.fus}/{q.gap}" for q in rs}))
        il = [q for q in rs if q.gap and q.fus]
        P("il.gap", bool(il))
        P("il.back_to_back", any(q.fus and not q.gap for q in rs))
        P("il.differs", len({(q.fus, q.gap) for q in rs}) > 1)
        if il:
            q = il[0]
            lo, hi = q.ext, q.ext + -(-(-(-q.size // bs)) // q.fus) * (q.fus + q.gap)
            P("il.gap_file", any(lo < e < hi and any(w.size for _, w in v) for e, v in self.starts.items()))
            P("il.last_part", bool(q.size % (q.fus * bs)))
            P("il.wide", q.fus > 1)
            P("il.xar", bool(q.xar))

    def uses(self, t, n, r, P, a):
        """The system use entries of an object's last record (for a relocated directory: of its placeholder), SP and ER at the root."""
        d, bs = self.d, t.bs
        if r is None or t.sp is None or r.fault:
            return
        r = n.last if n.path != "/" else r
        es = r.entries
        P("sue.sigs", list(dict.fromkeys(e.sig for e in es)))
        P("sue.areas", len(r.areas) - 1 or None)
        P("sue.er_order", [e.b[8:8 + e.b[4]].decode("latin1") for e in es if e.sig == "ER"])
        for x, y in zip(es, es[1:]):
            if x.sig == "CE" and x.area == y.area:
                P("sue.ce_st" if y.sig == "ST" else "sue.after_ce", True)
        st = [e for e in es if e.sig == "ST"]
        P("sue.st_tail", any(e.area < len(r.areas) and any(d.at(e.o + 4, max(0, r.areas[e.area][1] - e.o - 4))) for e in st))
        P("sue.no_st", bool(es) and not st)
        for o, end in r.areas[1:]:
            P("sue.before_dir", o < n.holder.start if n.holder else None)
            P("sue.ends_block", end % bs == 0 or None)
            P("sue.crosses_block", o // bs != (end - 1) // bs or None)
        ces = [e for e in es if e.sig == "CE"]
        P("sue.far_offset", any(b32(e.b, 12) >= bs for e in ces))
        P("sue.offset", b32(ces[0].b, 12) if ces else None)
        P("sue.unknown_version", [e.sig for e in es if e.ver != 1 and e.sig not in ir.SUSP_OWN and e.sig not in ("ZF", "Z2") and e.sig not in ir.FIXED])
        P("sue.unknown_ext", [e.sig for e in es if not e.known and e.sig not in ("AL",)])
        P("sue.pd_between", any(e.sig == "PD" for e in es[:-1]))
        first = d.at(r.su, 4)
        sig = bool(re.match(rb"[A-Z][A-Z0-9][\x04-\xff][\x01\x02]", first)) and r.su + 4 <= r.end
        P("sue.skip_differs", n.path != "/" and (t.skip == 0 and not sig or t.skip > 0 and (sig or r.end - r.su < t.skip)))
        if not t.rr:
            return
        px = r.first("PX")
        P("px.len", px and px.len)
        P("px.twice", len(r.every("PX")) > 1)
        P("px.missing", px is None and n.path != "/")
        own = n.dir.own() if n.dir else None
        p = own.first("PX") if own and own.first("PX") else px
        if p and p.len >= 36:
            mode = b32(p.b, 4)
            P("px.mode", f"{mode:o}")
            P("px.links", b32(p.b, 12))
            P("px.uid", b32(p.b, 20))
            P("px.gid", b32(p.b, 28))
            P("px.serial", b32(p.b, 36) if p.len >= 44 else None)
            P("px.special", sorted(k for k, v in (("setuid", 0o4000), ("setgid", 0o2000), ("sticky", 0o1000)) if mode & v))
            P("px.none", not mode & 0o777 and a["type"] != "symlink")
            P("px.hard_link", b32(p.b, 12) > 1 and a["type"] == "file" and any(q.size == r.size for m, q in self.starts.get(r.ext, ()) if m is not n))
        pn = r.first("PN")
        if pn and pn.len >= 20:
            P("pn.high", b32(pn.b, 4))
            P("pn.low", b32(pn.b, 12))
            P("pn.first", bool(px) and pn.o < px.o)
            P("pn.wide", (a.get("rdev") or [0, 0])[1] > 255)
        tfs = r.every("TF")
        if tfs:
            st = [(k, v, e.b[4] & 0x80) for e in tfs for k, v in ir.stamps(e)]
            P("tf.entries", len(tfs))
            P("tf.long", any(e.b[4] & 0x80 for e in tfs))
            P("tf.flags", sum({e.b[4] for e in tfs}) if len(tfs) == 1 else None)
            P("tf.names", [k for k, _, _ in st])
            when = [ir.date17(v) if g else ir.date7(v) for _, v, g in st]
            P("tf.zero", [k for (k, _, _), w in zip(st, when) if w is None])
            year = [int(v[:4]) if g and v[:4].isdigit() else 1900 + v[0] if not g else None for (_, v, g), w in zip(st, when) if w]
            P("tf.years", sorted({"past" if y < 1970 else "far" for y in year if y and (y < 1970 or y > 2038)}))
            P("tf.odd_year", any(y and (y < 1900 or y > 2155) for y in year))
            P("tf.zones", sorted({struct.unpack("b", v[-1:])[0] for _, v, _ in st if v} - {0}))
            P("tf.differs", any(w and ir.date7(r.date) and w[0] != ir.date7(r.date)[0] for w in when))
        self.nm(t, n, r, P)
        self.sl(r, P, a)
        rr = r.first("RR")
        if rr and rr.len >= 5:
            P("rr.omits", [k for b, k in ((1, "PX"), (2, "PN"), (4, "SL"), (8, "NM"), (16, "CL"), (32, "PL"), (64, "RE"), (128, "TF")) if r.first(k) and not rr.b[4] & b])
        cl = r.first("CL")
        P("rel.placeholder", bool(cl) or None)
        if cl and n.dir:
            up = n.dir.up()
            pl = up and up.first("PL")
            P("rel.pl", bool(pl) and b32(pl.b, 4) == n.holder.ext)
            moved = [q for f in t.dirs for q in f.recs if not q.fault and q.first("RE") and q.dir]
            there = next((q for q in moved if q.ext == n.dir.ext), None)
            mine = own.first("PX").b if own and own.first("PX") else b""
            P("rel.px_differs", bool(there) and bool(px) and there.first("PX") is not None and px.b != mine and there.first("PX").b != mine)
            P("rel.twin", bool(there) and any(q is not there and t.shown(q) == t.shown(there) for q in moved))
            below = [n.dir]
            for f in below:                                    # grows while it runs
                below += f.children
            P("rel.inside", any(q.first("CL") for f in below for q in f.recs if not q.fault))
            P("rel.sectors", n.dir.size // SECTOR)
        s = t.sf(n)
        if s:
            P("sf.size", s[0])
            P("sf.depth", s[1])
        z = t.zf(n)
        if z:
            ver, alg, head, log, size = z
            P("zf.version", ver)
            P("zf.sig", "ZF" if r.first("ZF") else "Z2")
            P("zf.algorithm", alg.decode("latin1"))
            P("zf.log2", log)
            P("zf.size", size)
            if 9 <= log <= 24:
                k, w = -(-size // (1 << log)), 4 if ver == 1 else 8
                P("zf.blocks", k)
                P("zf.partial", bool(size % (1 << log)))
                raw = t.stored(n, head, (k + 1) * w)
                if len(raw) == (k + 1) * w:
                    ptr = struct.unpack(f"<{k + 1}{'I' if w == 4 else 'Q'}", raw)
                    lens = [y - x for x, y in zip(ptr, ptr[1:])]
                    P("zf.zero_blocks", lens.count(0) or None)
                    P("zf.zero_last", bool(lens) and lens[-1] == 0)
                    P("zf.long_block", any(x > 1 << log for x in lens))
                    P("zf.whole_block", any(x == 1 << log for x in lens))
                P("zf.longer", sum(q.size for q in n.recs) > size > 0)
        elif a["type"] == "file":
            P("zf.magic_only", t.stored(n, 0, 8) in (ir.MAGIC1, ir.MAGIC2))

    def nm(self, t, n, r, P):
        nms = [e for e in r.every("NM") if e.len >= 5 and not e.b[4] & 0x26] if t.nm(r) is not None else []
        P("nm.entries", len(nms))
        P("nm.none", not nms and n.path != "/")
        P("nm.open_end", bool(nms) and bool(nms[-1].b[4] & 1))
        if not nms:
            return
        b = t.nm(r)
        P("nm.len", len(b))
        P("nm.differs", b != re.sub(rb"\.?;1$", b"", r.id))
        P("nm.high", any(c > 0x7F for c in b))
        try:
            b.decode("utf-8")
        except UnicodeDecodeError:
            P("nm.not_utf8", True)
        P("nm.area", any(e.area for e in nms))
        P("nm.space", b" " in b)
        P("nm.dots", b.count(b".") > 1)
        P("nm.dot_end", b.endswith(b"."))
        P("nm.version_end", b.endswith(b";1"))
        if n.holder and len(n.holder.recs) < 700:
            P("nm.case_twin", any(x is not r and not x.fault and x.id not in (b"\0", b"\1") and (t.nm(x) or b"") != b and (t.nm(x) or b"").lower() == b.lower() for x in n.holder.recs))

    def sl(self, r, P, a):
        c = ir.components(r)
        sls = r.every("SL")
        P("sl.entries", len(sls) or None)
        if not c:
            return
        P("sl.components", len(c))
        P("sl.root", bool(c[0][0] & 8))
        P("sl.root_alone", bool(c[0][0] & 8) and len(c) == 1)
        P("sl.root_inside", any(f & 8 for f, _, _ in c[1:]))
        P("sl.current", any(f & 2 for f, _, _ in c))
        P("sl.parent", any(f & 4 for f, _, _ in c))
        P("sl.blank", any(not f and not x for f, x, _ in c))
        P("sl.goes_on", any(f & 1 for f, _, _ in c))
        P("sl.new_entry", any(q[2] != p[2] and not p[0] & 1 for p, q in zip(c, c[1:])))
        P("sl.high", any(b > 0x7F for _, x, _ in c for b in x))
        P("sl.area", any(e.area for e in sls))
        P("sl.on_file", a["type"] == "file")

    def across(self):
        """What only one tree has. A file is told by where it lies, a folder by the files below it: one without any is told by nothing."""
        d, held = self.d, {}
        for k, nodes in self.listed.items():
            held[k] = {(n.last.ext, n.last.size) for n in nodes.values() if not n.dir and n.recs[0].size}
        if len(held) < 2:
            return
        under = {k: collections.defaultdict(list) for k in self.listed}
        for k, nodes in self.listed.items():
            for p, n in nodes.items():
                while not n.dir and (p := p.rpartition("/")[0]):
                    under[k][p].append(n)
        shown = "plain" if d.trees["plain"].rr else d.tree_name()
        for x in self.objects:
            k = {"rock-ridge": "plain"}.get(x["iso9660:entry.tree"], x["iso9660:entry.tree"])
            p = re.sub(r"^/[a-z]+:(?=/)", "", x["path"])
            n = self.listed[k].get(p)
            if n is None or p == "/":
                continue
            keys = {(q.last.ext, q.last.size) for q in ([n] if not n.dir else under[k].get(p, ())) if not q.dir and q.recs[0].size}
            self.put(x, "entry.only_here", bool(keys) and k == shown and not any(keys & v for j, v in held.items() if j != k))
            self.put(x, "entry.missing", bool(keys) and k != shown and not keys & held[shown])

    # ---- El Torito
    def boot(self, P):
        d, b = self.d, self.d.boot()
        if not b or b["beyond"]:
            return
        P("boot.entries", len(b["entries"]))
        P("boot.headers", len(b["headers"]))
        P("boot.final", bool(b["headers"]) and b["headers"][-1]["final"])
        P("boot.platform", b["platform"])
        P("boot.id", b["id"].rstrip(b"\0").decode("latin1"))
        P("boot.sum_wrong", bool(b["sum"]))
        P("boot.other_platform", any(h["platform"] != b["platform"] for h in b["headers"]))
        P("boot.empty_header", any(not h["count"] for h in b["headers"]))
        P("boot.rest", any(b["rest"]))
        P("boot.sectors", -(-(b["end"] - b["catalog"]) // SECTOR))
        bs, vol = d.le16(d.pvd + 128), d.le32(d.pvd + 80)
        files = collections.defaultdict(list)
        for k, nodes in self.listed.items():
            for n in nodes.values():
                if not n.dir and n.path != "/":
                    files[n.recs[0].ext * bs].append(sum(r.size for r in n.recs))
        es = b["entries"]
        for k, e in enumerate(es):
            x = {"path": f"<{k}>"}
            self.objects.append(x)
            Q = lambda n, v: self.put(x, "be." + n, v)  # noqa: E731
            for f in ("kind", "indicator", "media", "segment", "system", "count", "lba", "platform", "bytes"):
                Q(f, e[f])
            Q("extensions", len(e["extensions"]) or None)
            Q("odd_indicator", e["indicator"] not in (0x88, 0))
            Q("driver", e["kind"] == "section" and bool(e["media_byte"] & 0xC0))
            Q("partial", bool(e["count"] % 4))
            there = files.get(e["offset"], [])
            Q("count_short", e["media"] == 0 and any(n > e["count"] * 512 for n in there))
            Q("file_short", e["media"] in (1, 2, 3) and any(n < e["bytes"] for n in there))
            Q("unlisted", not there)
            Q("shared", sum(y["lba"] == e["lba"] for y in es) > 1)
            Q("between", e["kind"] == "section" and any(y["indicator"] == 0x88 for y in es[:k]) and any(y["indicator"] == 0x88 for y in es[k + 1:]))
            Q("past", e["offset"] >= vol * bs)
            m = d.at(e["offset"] + 446, 66)
            Q("partition", m[4] if e["media"] == 4 and m[64:] == b"\x55\xaa" else None)
            if there and k == 0:
                P("boot.file_blocks", e["offset"] // bs // max(e["lba"], 1))


def facts_md():
    """catalog/iso9660/facts.md, generated from VOCABULARY (tally.py facts-md)."""
    rows = ["# ISO 9660 facts", "",
            "Generated by `tools/corpus/common/tally.py facts-md --fs iso9660` from `VOCABULARY` in `tools/corpus/common/tally_iso9660.py`; do not edit by hand.", "",
            "Every fact of an ISO 9660 tally (fixture.md section 8) is `iso9660:<structure>.<field>`. The case rules (`case-rules.tsv`) are expressions over these "
            "facts. A name ending in `.` is a family: any name with that prefix. Scope `volume`: a fact of the disc; `object`: a fact of one file or directory of one "
            "tree, or of a boot entry. Source `read`: a field of the image; `computed`: the tally derives it from fields. A fact that does not "
            "hold is left out.", "",
            "| Fact | Scope | Source | Meaning |", "|---|---|---|---|"]
    rows += [f"| `{n}` | {scope} | {src} | {meaning.replace('|', '/')} |" for n, scope, src, meaning in VOCABULARY]
    return "\n".join(rows) + "\n"
