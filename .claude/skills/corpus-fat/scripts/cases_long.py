"""FAT-LFN: long names and their slots (designlib.py)."""
from designlib import Image

A = "abcdefghijklmnopqrstuvwxyz"
g = Image("fat-12-long-names", "12", defer=True, mount=["utf8"], purpose="Long names of every length, character and place, and sets of slots that are no name, on FAT12 with folders of 512-byte clusters.",
          accepted=[{"text": "reader word of FAT-LFN-020: reads-as-valid", "reason": "the record's word is that of the trailing dot; for the space in front it says that both names are listed and open their own data"}])


def one(n, names, rule=None, mistakes="", **k):
    """Without a rule: what a case that was taken away left."""
    with g.case(f"LFN-{n:03}", rule, mistakes, **k) if rule else g.left(f"LFN-{n:03}"):
        for i, x in enumerate([names] if isinstance(names, str) else names):
            g.w(x, 500 + 3 * n + i)


one(1, "Hello.txt", "lfn.valid & lfn.slots=1 & lfn.units=9 & lfn.padding=ffff", "long-names-ignored")
one(2, "ThirteenChars", "lfn.valid & lfn.units=13 & lfn.slots=1 & lfn.padding=none", "long-end-by-zero-only")
one(3, "LongFileName14")
one(4, "ABCDEFGHIJKLMnopqrstuvwxyz")
one(6, (A * 10)[:254])
one(7, (A * 10)[:255], "lfn.valid & lfn.units=255 & lfn.slots=20", "long-254-most")
with g.left("LFN-005"):
    g.w("Hello.txt", 515)
    g.w("Filled.txt", 516)
    g.ed("put", "slot:@/Hello.txt:1+24", "0000")
    g.ed("put", "slot:@/Hello.txt:1+28", "00000000")
    g.ed("put", "slot:@/Filled.txt:1+28", "20002000")
with g.left("LFN-008"):
    g.w("LongFileName14", 524)
    g.w("STAYS.TXT", 525)
    g.vm("sync")
    g.rm("LongFileName14")
one(9, "Hello.txt")
one(10, "LongFileName14")
with g.left("LFN-012"):
    g.mk("SUB")
    g.names("SUB", 1, 12)
    g.w("SUB/LongFileNameLast.txt", 536)
one(14, "LongFileNameLast.txt")
one(15, "LongFileNameLast.txt")
one(16, "LongFileNameLast.txt")
one(17, ("Zo\u00eb-\u00dcnic\u00f6de.txt", "\u0395\u03bb\u03bb\u03b7\u03bd\u03b9\u03ba\u03ac.txt", "\u0420\u0443\u0441\u0441\u043a\u0438\u0439.txt", "\u65e5\u672c\u8a9e.txt"),
    "lfn.valid & lfn.above_latin1 | lfn.valid & lfn.nonascii & !lfn.above_latin1", "name-ascii name-low-byte long-names-ignored")
one(18, "abcd\u00e9\u00dfefgh\u0416\u03a9\u0141\u0104")
one(21, (".hidden", "a.b.c", "...test"), "lfn.first_dot & lfn.dots=1 | lfn.dots=2 & !lfn.first_dot | lfn.first_dot & lfn.dots=3", "dot-names-skipped long-names-ignored")
one(22, "Readme.txt", "lfn.valid & lfn.case_only", "long-case-only-ignored")
one(23, "LongFileName.txt")
one(24, "Price\u20ac.txt")
with g.left("LFN-025"):
    g.mk("Long Directory Name")
    g.w("Long Directory Name/Inside it.txt", 575)
with g.left("LFN-026"):
    for v, t in ((1, "Read only"), (2, "Hidden"), (4, "System"), (7, "Hidden System")):
        g.w(f"{t} File.txt", 570 + v)
        g.attr(f"{t} File.txt", v)
one(27, ("SHORT.TXT", "LongFileName.txt", "README.TXT"), "dir.long=1 & dir.plain=2", "long-carried-over")
one(28, "Mixed Case Name.txt")
one(29, "a b+c,d;e=f[g].txt")
with g.left("LFN-030"):
    g.w("Readme.txt", 590)
    g.ed("put", "slot:@/Readme.txt:1+1", "52004500410044004d00")
    g.ed("put", "slot:@/README.TXT:1+14", "45002e005400580054000000")
one(32, "\u6565" * 255, "lfn.valid & lfn.utf8_bytes=765", "name-255-bytes")
with g.case("LFN-033", "lfn.slots=2 & lfn.why=sum & !lfn.valid", "long-sum-ignored"):
    g.w("Long File Name.txt", 599)
    g.ed("put", "entry:@/Long File Name.txt", "52454e414d454420545854")
with g.case("LFN-036", "lfn.deleted_before=2 & !lfn.slots", "long-from-deleted"):
    g.w("LongFileName.txt", 608)
    g.ed("put", "slot:@/LongFileName.txt:2", "e5")
    g.ed("put", "dir:@:3", "e5")
    g.ed("put", "dir:@:4", "52454e414d454420545854")
for n, edits, rule, mistakes in (
        (37, [("slot:@/LongFileName14:2", "43")], "lfn.slots=2 & lfn.ids=4301 & lfn.why=order", "long-any-order"),
        (38, [("slot:@/LongFileName14:1", "02")], "lfn.slots=2 & lfn.ids=4202 & !lfn.valid", "long-order-unchecked"),
        (39, [], None, ""),                                     # without a rule: what a case that was taken away left
        (40, [("dir:@:2", "02")], "lfn.ids=0201 & lfn.why=first", "long-first-bit-ignored"),
        (41, [("dir:@:3", "41")], "lfn.ids=4241 & lfn.starts=2", "long-any-order"),
        (43, [("dir:@:2+13", "38")], "lfn.sums_differ & !lfn.valid", "long-sum-ignored"),
        (47, [("dir:@:3+14", "0000")], "lfn.valid & lfn.behind_zero", "name-zero-ignored")):
    with g.case(f"LFN-{n:03}", rule, mistakes) if rule else g.left(f"LFN-{n:03}"):
        g.w("LongFileName14", 500 + 3 * n)
        for a, b in edits:
            g.ed("put", a, b)
        if n == 39:                                            # the two slots change places whole, by way of a free slot
            for a, b in ((2, 9), (3, 2), (9, 3)):
                g.ed("copy", f"dir:@:{a}", f"dir:@:{b}", 32)
            g.ed("fill", "dir:@:9", 32, "0")
with g.case("LFN-044", "lfn.slots=1 & lfn.ids=42 & !lfn.valid", "long-any-order"):
    g.w("LongFileName.txt", 632)
    g.ed("entry", "@:3", "OTHER   TXT", "0x20", "0", "0")
with g.case("LFN-046", "lfn.valid & lfn.over_clusters=3 & lfn.units=255", "long-set-in-cluster"):
    g.mk("D1")
    g.names("D1", 1, 12, "F%02d.TXT")
    g.w("D1/" + (A * 10)[:255], 638)
with g.case("LFN-048", "lfn.valid & lfn.stale_before", "long-no-restart"):
    g.w("LongFileName14", 0)
    g.ed("slots", "@:3", "Second.Txt", "SECOND  TXT")
    g.ed("entry", "@:4", "SECOND  TXT", "0x20", "0", "0")
with g.case("LFN-049", "lfn.valid & lfn.ffff | lfn.valid & lfn.padding=unterminated", "name-ends-at-ffff", held="the driver writes one of the forms, the edit makes the other"):
    g.w("a\uffffb.txt", 647)
    g.w("abcdefghijkl\uffff", 648)
    g.w("Hello.txt", 649)
    g.ed("put", "slot:@/Hello.txt:1+22", "ffff")

for v, name, rule in (("one-slot", "abcdefghi\U0001f600.txt", None), ("two-slots", "abcdefghijkl\U0001f600.txt", None)):
    with g.case("LFN-019", "lfn.valid & lfn.pair | lfn.valid & lfn.lone", "surrogates-one-by-one lone-surrogate-replaced high-half-pair-unbounded", held="the driver writes the pairs, the edit makes the lone halves"):
        g.w(name, 556 + len(name))
with g.case("LFN-019"):
    for k, (n, unit) in enumerate((("lone high.txt", "3dd8"), ("lone low.txt", "00de"))):
        g.w(n, 580 + k)
        g.ed("put", f"slot:@/{n}:1+9", unit)
    g.w("abcdefghijklm", 582)                                 # one full slot: its last unit becomes a high half with nothing behind it
    g.ed("put", "slot:@/abcdefghijklm:1+30", "3dd8")
with g.case("LFN-020", "lfn.valid & lfn.last_dot | lfn.valid & lfn.first_space", "long-trimmed", "a name with a space in front, beside the name without it"):
    g.w("lead.txt", 560)
    g.w(" lead.txt", 660)

im = Image("fat-12-long-names-as-msdos", "12", mtype="msdos", purpose="Slots of long names, read by a driver that knows short names only.")
with im.left("LFN-031"):
    im.w("LONGFI~1.TXT", 593)
    im.w("NEXT.TXT", 594)
    im.ed("copy", "dir:@:3", "dir:@:5", 32)
    im.ed("copy", "dir:@:2", "dir:@:4", 32)
    im.ed("slots", "@:2", "LongFileName.txt", "LONGFI~1TXT")

im = Image("fat-12-names-cp850", "12", page_only=True, mount=["codepage=850", "utf8"], purpose="A long name whose short name begins with 05 on disk, for the letter that code page 850 has at 0xE5.")
with im.case("LFN-011", "lfn.valid & entry.first_byte=5 & lfn.sum_right", "sum-of-shown-byte"):
    im.w("\u00d5test.txt", 533)

im = Image("fat-12-names-exact", "12", mount=["check=s"], purpose="Two long names in one folder that differ in the case of a letter only, mounted with check=s.")
with im.case("LFN-045", "lfn.valid & entry.case_twin", "lookup-folds"):
    im.w("LongFileName", 635)
    im.w("LongFilename", 735)

im = Image("fat-12-name-with-last-dot", "12", readonly=True, purpose="A long name that ends in a dot, from mtools: listed, but no name opens it on Linux.")
with im.case("LFN-020", None, "lookup-is-listing", root=True):
    im.src("e", 560)
    im.src("NEXT.TXT", 561)
    im.host("mcopy", "-i", "$IMG", "$SRC/e", "::trailingname.")
    im.host("mcopy", "-i", "$IMG", "$SRC/NEXT.TXT", "::NEXT.TXT")

im = Image("fat-12-name-of-half-pairs", "12", mount=["utf8"], purpose="A long name of nothing but half a surrogate pair: with utf8 it has no character, and the folder ends there with an error.")
with im.case("LFN-050", "lfn.only_lone", "lone-surrogate-replaced"):
    im.w("BEFORE.TXT", 650)
    im.w("x lower.txt", 651)
    im.w("LATER.TXT", 652)
    im.ed("slots", "@:3", "x", "XLOWER~1TXT")
    im.ed("put", "dir:@:3+1", "00dc0000ffffffffffff")


im = Image("fat-12-create-stopped", "12", purpose="A create that stopped: the slots of a long name fill the last two entries of a folder, and no short entry follows.")
with im.case("LFN-035", "dir.orphans=2 & dir.orphans_last & !dir.end", "orphan-set-shown"):
    im.mk("D1")
    im.names("D1", 1, 12, "F%02d.TXT")
    im.ed("slots", "@/D1:14", "Lost name.data", "LOSTNA~1DAT")

im = Image("fat-12-short-name-deleted", "12", purpose="A long name whose short entry a driver without long names deleted: the slots are still live.")
with im.case("LFN-042", "dir.orphans=2 & dir.deleted=1 & !dir.deleted_slots", "orphan-set-shown"):
    im.w("LongFileName14", 0)
    im.w("BEHIND.TXT", 626)
    im.ed("put", "dir:@:4", "e5")
