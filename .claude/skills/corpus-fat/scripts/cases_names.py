"""SFN: the 11 bytes of a short name, its case bits and its code page (designlib.py)."""
from designlib import Image

g = Image("fat-val-16-short-names", "16", defer=True, mount=["utf8"], purpose="Short names of every shape that Linux or an older system leaves, on FAT16: lengths, spaces, special characters, case bits, tails, deleted entries.")


def named(n, cid, name, rule=None, mistakes="", size=600, **k):
    """One file whose stored 11 bytes are given: written as SUBJECT.TXT, renamed on the unmounted image. `n`: the number of the folder on the disk. Without a case: files that stay for none."""
    with g.case(cid, rule, mistakes, **k) if cid else g.left(f"FAT-SFN-{n:03}"):
        g.w("SUBJECT.TXT", size + n)
        g.w("SECOND.TXT", 300 + n)
        g.ed("name", "@/SUBJECT.TXT", name)


with g.left("FAT-SFN-001"):
    g.w("A.TXT", 611)
    g.w("BEHIND.TXT", 612)
    g.vm("sync")
    g.rm("A.TXT")
named(2, "FAT-VAL-SFN-001", "hex:05454c4c4f202020545854", "entry.first_byte=5", "kanji-05-deleted kanji-05-kept")
for n, cid, name, rule, m in ((3, "FAT-VAL-SFN-002", "ABCDEFGH.TXT", "entry.base_len=8 & entry.ext_len=3 & !lfn.slots", "short-full-base-no-dot"),
                              (4, "FAT-VAL-SFN-003", "README", "entry.base_len=6 & entry.ext_len=0 & !lfn.slots", "short-dot-always"),
                              (5, "FAT-VAL-SFN-004", "A.B", "entry.base_len=1 & entry.ext_len=1 & !lfn.slots", "short-spaces-kept")):
    with g.case(cid, rule, m):
        g.w(name, 600 + n)
with g.case("FAT-VAL-SFN-005", "entry.name_space & !lfn.slots", "short-stops-at-space"):
    for k, (tmp, name) in enumerate((("BASE.TXT", "MY FILE TXT"), ("EXT.TXT", "A       T X"))):
        g.w(tmp, 620 + k)
        g.ed("name", f"@/{tmp}", name)
with g.case("FAT-VAL-SFN-006", "entry.name_special & entry.base_len=8 & !entry.name_illegal & !entry.tail & !lfn.slots", "short-special-replaced"):
    for k, name in enumerate(("!#$%&'().-@^", "_`{}~123.456")):
        g.w(f"T{k}.TXT", 625 + k)
        g.ed("name", f"@/T{k}.TXT", name)
with g.left("FAT-SFN-008"):
    g.mk("D")
    g.w("D/INSIDE.TXT", 608)
with g.left("FAT-SFN-009"):
    g.w("FILE1.TXT", 609)
    g.w("FILE2.TXT", 610)
    g.vm("sync")
    g.rm("FILE1.TXT")
named(10, None, "hex:41e5424331202020545854")
with g.case("FAT-VAL-SFN-007", "dir.end_dirty & dir.files=1", "zero-is-free"):
    for k in range(3):
        g.w(f"FILE{k}.TXT", 640 + k)
    for k in (1, 2):
        g.ed("fat", f"clus:@/FILE{k}.TXT:0", "0")
    g.ed("put", "entry:@/FILE1.TXT+20", "0000")
    g.ed("put", "entry:@/FILE1.TXT+26", "000000000000")
    g.ed("put", "entry:@/FILE2.TXT+26", "000000000000")
    g.ed("put", "entry:@/FILE1.TXT+0", "00")
with g.case("FAT-VAL-SFN-008", "entry.name_high & entry.first_byte=0x80", "codepage-latin1 name-ascii short-trimmed-after-decoding"):
    g.w("SUBJECT.TXT", 612)
    g.w("SECOND.TXT", 312)
    g.ed("name", "@/SUBJECT.TXT", "hex:80818283312020205458542b"[:26])
    g.w("ABC.TXT", 712)                                        # beside it: 'ABC' and the character 0xFF, which page 437 reads as a no-break space
    g.w("HIDDEN.TXT", 812)
    g.ed("name", "@/HIDDEN.TXT", "hex:414243ff20202020545854")
for n, cid, bits, mistakes, rule in (
        (18, "FAT-VAL-SFN-011", 0x08, "case-bits-ignored case-bits-swapped", "entry.ntres=8 & !lfn.slots"), (19, "FAT-VAL-SFN-012", 0x10, "case-bits-ignored case-bits-any", "entry.ntres=16 & !lfn.slots"),
        (20, None, 0x18, "", None)):                                   # without a case: files that stay for none
    with g.case(cid, rule, mistakes) if cid else g.left(f"FAT-SFN-{n:03}"):
        g.w("README.TXT", 640 + n)
        g.w("OTHER.TXT", 340 + n)
        g.ed("set", "entry:@/README.TXT+ntres", hex(bits))
with g.left("FAT-SFN-021"):
    for k, (n, b) in enumerate((("12345678.123", 0x18), ("README", 0x10))):
        g.w(n, 661 + k)
        g.ed("set", f"entry:@/{n}+ntres", hex(b))
with g.left("FAT-SFN-022"):
    g.w("Long File Name.txt", 662)
    g.ed("set", "entry:@/Long File Name.txt+ntres", "8")
with g.left("FAT-SFN-023"):
    g.w("README.TXT", 663)
    g.ed("set", "entry:@/README.TXT+ntres", "0xC7")
    g.w("README2.TXT", 763)
    g.ed("set", "entry:@/README2.TXT+ntres", "0x19")
with g.left("FAT-SFN-024"):
    g.w("Foo.txt", 664)
with g.left("FAT-SFN-025"):
    for x in "ABC":
        g.w(f"LongNameFile{x}.txt", 660 + ord(x))
with g.left("FAT-SFN-026"):
    for k, x in enumerate("AB"):
        g.w(f"LongNameFile{x}.txt", 666 + k)
    g.ed("name", "@/LongNameFileA.txt", "LONGN~10TXT")
    g.ed("name", "@/LongNameFileB.txt", "L~999999TXT")
with g.left("FAT-SFN-027"):
    g.w("longfile_10.txt", 667)
    g.ed("name", "@/longfile_10.txt", "LO1A2B~3TXT")
with g.left("FAT-SFN-028"):
    g.w(".config.backup.html", 668)
with g.left("FAT-SFN-031"):
    g.w("A~1.TXT", 671)
with g.case("FAT-VAL-SFN-013", "entry.ntres=32 & lfn.valid", "long-names-ignored short-decoded-checked"):
    g.w("longfile_10.txt", 672)
    g.ed("set", "entry:@/longfile_10.txt+ntres", "0x20")
    g.ed("name", "@/longfile_10.txt", "hex:202f8d13f1a702c41b9e35")       # no name at all: the long one stands for it
with g.left("FAT-SFN-033"):
    g.w("TEST.TXT", 673)
    g.ed("name", "@/TEST.TXT", "FSCK0000000")
with g.left("FAT-SFN-037"):
    g.w("SUBJECT.TXT", 677)
    g.ed("name", "@/SUBJECT.TXT", "A[B]+=;,TXT")
with g.case("FAT-VAL-SFN-017", "entry.name_lower & entry.ntres=0 & !lfn.slots", "short-raised", "the lower-case bytes show as they are stored; nothing else differs"):
    g.w("README.TXT", 679)
    g.ed("name", "@/README.TXT", "readme  txt")

with g.case("FAT-VAL-SFN-019", "entry.name_hex=4155582020202020545854 | entry.name_hex=434f4e2020202020202020", "dos-device-names-left-out"):
    g.w("AUX.TXT", 685)
    g.w("CON", 686)
    g.w("BEHIND.TXT", 687)


# ---- code pages: a mount option for each
PAGE932 = [(14, "FAT-VAL-SFN-009", "hex:82a0834131202020545854", "codepage-437 codepage-single-byte codepage-932-plain-sjis", "entry.name_hex=82a0834131202020545854"),
           (16, "FAT-VAL-SFN-010", "hex:4142434445464782414243", "pair-over-fields", "entry.name_hex=4142434445464782414243"),
           (17, None, "hex:0541424320202020545854", "", None),       # without a case: files that stay for none
           (35, "FAT-VAL-SFN-014", "hex:8341414243202020545854", "case-bits-ignored codepage-single-byte case-bits-before-decoding", "entry.name_hex=8341414243202020545854 & entry.ntres=8"),
           (38, "FAT-VAL-SFN-016", "hex:b1b2b33120202020545854", "codepage-437", "entry.name_hex=b1b2b33120202020545854"),
           (42, None, "hex:8241423120202020545854", "", None)]
im = Image("fat-val-16-names-cp932", "16", mount=["codepage=932", "utf8"], purpose="Short names with bytes above 0x7F, read with code page 932.")
for n, cid, raw, mistakes, rule in PAGE932:
    with im.case(cid, rule, mistakes) if cid else im.left(f"FAT-SFN-{n:03}"):
        im.w("SUBJECT.TXT", 600 + n)
        im.w("SECOND.TXT", 300 + n)
        im.ed("name", "@/SUBJECT.TXT", raw)
        if n == 14:                                        # a pair of the IBM extensions, which plain Shift_JIS does not have
            im.w("IBM.TXT", 714)
            im.ed("name", "@/IBM.TXT", "hex:fbfc3120202020" "20545854")
        if n == 35:
            im.ed("set", "dir:@:2+ntres", "8")

im = Image("fat-val-sfn-018", "16", page_only=True, mount=["codepage=932", "utf8"], purpose="A code page 932 name whose second byte is a backslash in ASCII.")
with im.case("FAT-VAL-SFN-018", "entry.name_hex=955c202020202020545854 & lfn.valid | entry.name_hex=835c202020202020545854 & !lfn.slots", "short-bad-hides-long short-bad-hidden",
             held="the mounted writes make the name with the long name; the edit writes the second form, without one"):
    im.w("\u8868.txt", 0)
    im.w("SECOND.TXT", 644)
    im.w("SUBJECT.TXT", 744)
    im.ed("name", "@/SUBJECT.TXT", "hex:835c202020202020545854")
