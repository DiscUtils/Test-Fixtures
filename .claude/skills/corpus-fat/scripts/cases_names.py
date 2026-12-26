"""FAT-SFN: the 11 bytes of a short name, its case bits and its code page (designlib.py)."""
from designlib import Image

g = Image("fat-16-short-names", "16", defer=True, mount=["utf8"], purpose="Short names of every shape that Linux or an older system leaves, on FAT16: lengths, spaces, special characters, case bits, tails, deleted entries.")


def named(n, name, rule, mistakes, size=600, **k):
    """One file whose stored 11 bytes are given: written as SUBJECT.TXT, renamed on the unmounted image."""
    with g.case(f"SFN-{n:03}", rule, mistakes, **k):
        g.w("SUBJECT.TXT", size + n)
        g.w("SECOND.TXT", 300 + n)
        g.ed("name", "@/SUBJECT.TXT", name)


with g.case("SFN-001", "dir.deleted=1 & dir.deleted_first & dir.deleted_live", "deleted-is-end deleted-shown"):
    g.w("A.TXT", 611)
    g.w("BEHIND.TXT", 612)
    g.vm("sync")
    g.rm("A.TXT")
named(2, "hex:05454c4c4f202020545854", "entry.first_byte=5", "kanji-05-deleted kanji-05-kept")
for n, name, rule, m in ((3, "ABCDEFGH.TXT", "entry.base_len=8 & entry.ext_len=3 & !lfn.slots", "short-full-base-no-dot"),
                         (4, "README", "entry.base_len=6 & entry.ext_len=0 & !lfn.slots", "short-dot-always"),
                         (5, "A.B", "entry.base_len=1 & entry.ext_len=1 & !lfn.slots", "short-spaces-kept")):
    with g.case(f"SFN-{n:03}", rule, m):
        g.w(name, 600 + n)
with g.case("SFN-006", "entry.name_space & !lfn.slots", "short-stops-at-space"):
    for k, (tmp, name) in enumerate((("BASE.TXT", "MY FILE TXT"), ("EXT.TXT", "A       T X"))):
        g.w(tmp, 620 + k)
        g.ed("name", f"@/{tmp}", name)
with g.case("SFN-007", "entry.name_special & entry.base_len=8 & !entry.name_illegal & !entry.tail & !lfn.slots", "short-special-replaced"):
    for k, name in enumerate(("!#$%&'().-@^", "_`{}~123.456")):
        g.w(f"T{k}.TXT", 625 + k)
        g.ed("name", f"@/T{k}.TXT", name)
with g.case("SFN-008", "dir.dot & dir.dotdot & dir.entries=1 & dir.level=3", "dots-shown"):
    g.mk("D")
    g.w("D/INSIDE.TXT", 608)
with g.case("SFN-009", "dir.deleted=1 & dir.files=1", "deleted-shown"):
    g.w("FILE1.TXT", 609)
    g.w("FILE2.TXT", 610)
    g.vm("sync")
    g.rm("FILE1.TXT")
named(10, "hex:41e5424331202020545854", "entry.name_e5_inside", "e5-anywhere-deleted")
with g.case("SFN-011", "dir.end_dirty & dir.files=1", "zero-is-free"):
    for k in range(3):
        g.w(f"FILE{k}.TXT", 640 + k)
    for k in (1, 2):
        g.ed("fat", f"clus:@/FILE{k}.TXT:0", "0")
    g.ed("put", "entry:@/FILE1.TXT+20", "0000")
    g.ed("put", "entry:@/FILE1.TXT+26", "000000000000")
    g.ed("put", "entry:@/FILE2.TXT+26", "000000000000")
    g.ed("put", "entry:@/FILE1.TXT+0", "00")
with g.case("SFN-012", "entry.name_high & entry.first_byte=0x80", "codepage-latin1 name-ascii short-trimmed-after-decoding"):
    g.w("SUBJECT.TXT", 612)
    g.w("SECOND.TXT", 312)
    g.ed("name", "@/SUBJECT.TXT", "hex:80818283312020205458542b"[:26])
    g.w("ABC.TXT", 712)                                        # beside it: 'ABC' and the character 0xFF, which page 437 reads as a no-break space
    g.w("HIDDEN.TXT", 812)
    g.ed("name", "@/HIDDEN.TXT", "hex:414243ff20202020545854")
for n, raw, bits, mistakes, rule in (
        (18, "README  TXT", 0x08, "case-bits-ignored case-bits-swapped", "entry.ntres=8 & !lfn.slots"), (19, "README  TXT", 0x10, "case-bits-ignored case-bits-any", "entry.ntres=16 & !lfn.slots"),
        (20, "README  TXT", 0x18, "case-bits-ignored", "entry.ntres=24 & !lfn.slots & entry.ext_len=3")):
    with g.case(f"SFN-{n:03}", rule, mistakes):
        g.w("README.TXT", 640 + n)
        g.w("OTHER.TXT", 340 + n)
        g.ed("set", "entry:@/README.TXT+ntres", hex(bits))
with g.case("SFN-021", "entry.ntres=24 & entry.ext_len=3 & entry.name_hex~3132333435363738 | entry.ntres=16 & entry.ext_len=0", "case-bits-added",
            "the bits lower letters only: digits and a missing extension show as they are stored"):
    for k, (n, b) in enumerate((("12345678.123", 0x18), ("README", 0x10))):
        g.w(n, 661 + k)
        g.ed("set", f"entry:@/{n}+ntres", hex(b))
with g.case("SFN-022", "entry.ntres=8 & lfn.valid", "case-bits-over-long"):
    g.w("Long File Name.txt", 662)
    g.ed("set", "entry:@/Long File Name.txt+ntres", "8")
with g.case("SFN-023", "entry.ntres=0xC7 & !lfn.slots | entry.ntres=0x19 & !lfn.slots", "ntres-nonzero-lower case-byte-as-value"):
    g.w("README.TXT", 663)
    g.ed("set", "entry:@/README.TXT+ntres", "0xC7")
    g.w("README2.TXT", 763)
    g.ed("set", "entry:@/README2.TXT+ntres", "0x19")
with g.case("SFN-024", "lfn.valid & lfn.case_only & entry.ntres=0", "long-names-ignored"):
    g.w("Foo.txt", 664)
with g.case("SFN-025", "entry.tail=1 & lfn.valid & !entry.tail_hex", "long-names-ignored"):
    for x in "ABC":
        g.w(f"LongNameFile{x}.txt", 660 + ord(x))
with g.case("SFN-026", "entry.tail>=10 & lfn.valid", "long-names-ignored"):
    for k, x in enumerate("AB"):
        g.w(f"LongNameFile{x}.txt", 666 + k)
    g.ed("name", "@/LongNameFileA.txt", "LONGN~10TXT")
    g.ed("name", "@/LongNameFileB.txt", "L~999999TXT")
with g.case("SFN-027", "entry.tail_hex & lfn.valid & entry.type=file", "long-names-ignored"):
    g.w("longfile_10.txt", 667)
    g.ed("name", "@/longfile_10.txt", "LO1A2B~3TXT")
with g.case("SFN-028", "entry.tail=1 & lfn.first_dot & lfn.dots=3", "dot-names-skipped"):
    g.w(".config.backup.html", 668)
with g.case("SFN-031", "entry.tail=1 & !lfn.slots", "tail-is-generated"):
    g.w("A~1.TXT", 671)
with g.case("SFN-032", "entry.ntres=32 & lfn.valid", "long-names-ignored short-decoded-checked"):
    g.w("longfile_10.txt", 672)
    g.ed("set", "entry:@/longfile_10.txt+ntres", "0x20")
    g.ed("name", "@/longfile_10.txt", "hex:202f8d13f1a702c41b9e35")       # no name at all: the long one stands for it
with g.case("SFN-033", "entry.name_hex=4653434b30303030303030", "-", "a name like any other: only fsck.fat knows how it came about"):
    g.w("TEST.TXT", 673)
    g.ed("name", "@/TEST.TXT", "FSCK0000000")
with g.case("SFN-037", "entry.name_illegal & !lfn.slots & entry.name_hex=415b425d2b3d3b2c545854", "short-special-replaced"):
    g.w("SUBJECT.TXT", 677)
    g.ed("name", "@/SUBJECT.TXT", "A[B]+=;,TXT")
with g.case("SFN-039", "entry.name_lower & entry.ntres=0 & !lfn.slots", "short-raised", "the lower-case bytes show as they are stored; nothing else differs"):
    g.w("README.TXT", 679)
    g.ed("name", "@/README.TXT", "readme  txt")

with g.case("SFN-045", "entry.name_hex=4155582020202020545854 | entry.name_hex=434f4e2020202020202020", "dos-device-names-left-out"):
    g.w("AUX.TXT", 685)
    g.w("CON", 686)
    g.w("BEHIND.TXT", 687)

im = Image("fat-16-names-without-tails", "16", mount=["nonumtail"], purpose="Short names that Linux made with nonumtail: no ~1 behind the first eight characters.")
with im.case("SFN-041", "lfn.valid & !entry.tail & lfn.units=16 & entry.base_len=8 & !lfn.is_short & !lfn.case_only", "long-names-ignored"):
    im.w("LongFileName.txt", 681)

m = Image("fat-12-mtools-names", "12", readonly=True, mount=["utf8"], purpose="A floppy that mtools wrote: lower-case names kept in the case bits, code page 850.")
with m.case("SFN-029", "entry.ntres=24 & !lfn.slots", "case-bits-ignored", root=True):
    m.src("readme.txt", 669)
    m.src("Mixed Name.txt", 670)
    m.host("mcopy", "-i", "$IMG", "$SRC/readme.txt", "$SRC/Mixed Name.txt", "::")

# ---- code pages: a mount option for each
PAGES = (("932", [(14, "hex:82a0834131202020545854", "codepage-437 codepage-single-byte codepage-932-plain-sjis", "entry.name_hex=82a0834131202020545854"),
                  (16, "hex:4142434445464782414243", "pair-over-fields", "entry.name_hex=4142434445464782414243"),
                  (17, "hex:0541424320202020545854", "kanji-05-kept codepage-single-byte", "entry.name_hex=0541424320202020545854"),
                  (35, "hex:8341414243202020545854", "case-bits-ignored codepage-single-byte case-bits-before-decoding", "entry.name_hex=8341414243202020545854 & entry.ntres=8"),
                  (38, "hex:b1b2b331202020205458 54".replace(" ", ""), "codepage-437", "entry.name_hex=b1b2b33120202020545854"),
                  (42, "hex:8241423120202020545854", "codepage-pair-unchecked", "entry.name_hex=8241423120202020545854")]),
         ("936", [(15, "hex:b0a1b0a231202020545854", "codepage-437 codepage-single-byte", "entry.name_hex=b0a1b0a231202020545854"),
                  (40, "hex:41ff423120202020545854", "codepage-437", "entry.name_hex=41ff423120202020545854")]),
         ("874", [(13, "hex:8142433120202020545854", "codepage-437", "entry.name_hex=8142433120202020545854")]))
for page, cases in PAGES:
    im = Image(f"fat-16-names-cp{page}", "16", mount=[f"codepage={page}", "utf8"], purpose=f"Short names with bytes above 0x7F, read with code page {page}.")
    for n, raw, mistakes, rule in cases:
        with im.case(f"SFN-{n:03}", rule, mistakes):
            im.w("SUBJECT.TXT", 600 + n)
            im.w("SECOND.TXT", 300 + n)
            im.ed("name", "@/SUBJECT.TXT", raw)
            if n == 14:                                        # a pair of the IBM extensions, which plain Shift_JIS does not have
                im.w("IBM.TXT", 714)
                im.ed("name", "@/IBM.TXT", "hex:fbfc3120202020" "20545854")
            if n == 35:
                im.ed("set", "dir:@:2+ntres", "8")

im = Image("fat-16-names-lower-by-page", "16", mount=["utf8"], purpose="Case bits on letters above 0x7F of code page 437.")
with im.case("SFN-036", "entry.ntres=8 & entry.name_hex=8090414220202020545854", "lower-ascii-only case-bits-ignored"):
    im.w("SUBJECT.TXT", 636)
    im.ed("name", "@/SUBJECT.TXT", "hex:8090414220202020545854")
    im.ed("set", "dir:@:2+ntres", "8")

im = Image("fat-16-names-ascii-charset", "16", mount=["iocharset=ascii"], purpose="A short name with an accent, read with a character set that does not have it.")
with im.case("SFN-030", "entry.name_hex=9045535420202020545854", "charset-utf8"):
    im.w("TEST.TXT", 630)
    im.ed("name", "@/TEST.TXT", "hex:9045535420202020545854")

im = Image("fat-16-names-shown-lower", "16", mount=["shortname=lower"], purpose="Short names without case bits, mounted with shortname=lower.")
with im.case("SFN-034", "entry.ntres=0 & !lfn.slots & entry.name_hex=524541444d452020545854", "short-never-lower"):
    im.w("README.TXT", 634)

im = Image("fat-16-name-byte-7f", "16", purpose="A short name with the byte 0x7F, below a long name.")
with im.case("SFN-043", "entry.name_hex=417f42202020202054585 4".replace(" ", ""), "long-names-ignored"):
    im.raw("", "417f422e747874")
    im.w("SECOND.TXT", 643)

im = Image("fat-16-name-trail-5c", "16", page_only=True, mount=["codepage=932", "utf8"], purpose="A code page 932 name whose second byte is a backslash in ASCII.")
with im.case("SFN-044", "entry.name_hex=955c202020202020545854 & lfn.valid | entry.name_hex=835c202020202020545854 & !lfn.slots", "short-bad-hides-long short-bad-hidden",
             held="the mounted writes make the name with the long name; the edit writes the second form, without one"):
    im.w("\u8868.txt", 0)
    im.w("SECOND.TXT", 644)
    im.w("SUBJECT.TXT", 744)
    im.ed("name", "@/SUBJECT.TXT", "hex:835c202020202020545854")
