"""The first valid images: the plain volume, Rock Ridge beside Joliet and an enhanced tree, a boot disc, files of several sections, zisofs."""
import calendar

T = lambda y, mo, d: calendar.timegm((y, mo, d, 12, 0, 0))     # noqa: E731


def images(dl):
    plain(dl)
    rock_ridge(dl)
    boot(dl)
    sections(dl)
    zisofs(dl)


def plain(dl):
    im = dl.Image("iso9660-plain-level1", dl.MKISOFS, purpose="a plain volume of level 1 names, written by mkisofs without an option")
    for c in ("VD-001", "PATHTABLE-001"):
        im.case(c, root=True)
    with im.case("DIR-001"):
        im.dir("EMPTY")
    with im.case("DIR-002"):
        im.many(*[f"F{n:02}.DAT" for n in range(60)])
    with im.case("FILE-004"):
        im.w("A.DAT", 3000)
        im.do("ln", "@A.DAT", "@B.DAT")
        im.dir("D")
        im.do("ln", "@A.DAT", "@D/C.DAT")
    with im.case("NAME-001"):
        im.w("name.ext")
    with im.case("NAME-002"):
        im.w("NAME")
    with im.case("NAME-014"):
        im.w("A/F.TXT")
    with im.case("NAME-016"):
        im.w("FOO.", 300)
        im.w("FOO/G.TXT", 400)
    with im.case("PATHTABLE-001"):
        im.dir("/DE", "/ABC/FGH")
    with im.case("TIME-004"):
        im.w("Y2038.TXT")
        im.w("Y2155.TXT")
        im.time("Y2038.TXT", T(2038, 6, 15))
        im.time("Y2155.TXT", T(2155, 6, 15))
    with im.case("TIME-005"):
        im.w("Y1902.TXT")
        im.w("Y1969.TXT")
        im.time("Y1902.TXT", T(1902, 6, 15))
        im.time("Y1969.TXT", T(1969, 7, 20))
    with im.case("TIME-006"):
        im.w("FILE.TXT")


def rock_ridge(dl):
    im = dl.Image("iso9660-rock-ridge-joliet", [*dl.XORRISO, "-J", "-joliet-long", "-iso-level", "4", "-input-charset", "utf-8"],
                  purpose="three trees of one disc: Rock Ridge in the primary one, Joliet and an enhanced one, whose names and attributes differ")
    with im.case("TREE-001", root=True):
        im.w("/Mixed Name.txt", 1200)
        im.link("/link", "Mixed Name.txt")
        im.do("chmod", "0640", "@/Mixed Name.txt")
        im.do("chown", "1000:1000", "@/Mixed Name.txt")
    im.case("SUSP-001", root=True)
    with im.case("RRNAME-001"):
        im.w("Long Mixed-Case Name.txt")
    with im.case("RRNAME-003"):
        im.w("x" * 200)
    with im.case("RRNAME-004"):
        im.w("a" * 255)
    with im.case("RRNAME-005"):
        im.w("caf\u00e9")
    with im.case("RRNAME-006"):
        im.many("Case.txt", "case.txt", "with space", "a.b.c", "trail.", "semi;1", size=100)
    with im.case("RRATTR-001"):
        im.w("a.txt")
        im.do("chmod", "0640", "@a.txt")
        im.do("chown", "1000:100", "@a.txt")
    with im.case("RRATTR-003"):
        im.dir("dir1")
        im.do("chmod", "0750", "@dir1")
        im.do("chown", "1000:0", "@dir1")
    with im.case("RRATTR-004"):
        for n, m in (("suid", "4755"), ("sgid", "2755"), ("none", "0000")):
            im.w(n, 50)
            im.do("chmod", m, "@" + n)
        im.dir("sticky")
        im.do("chmod", "1777", "@sticky")
    with im.case("RRATTR-005"):
        im.w("a.txt")
        im.do("chown", "100000:200000", "@a.txt")
    with im.case("RRATTR-007"):
        im.do("mkfifo", "@pipe")
        im.ops("socket", "sock")
    with im.case("RRATTR-009"):
        im.do("mknod", "@null", "c", "1", "3")
        im.do("mknod", "@sda", "b", "8", "1")
    with im.case("RRLINK-001"):
        im.w("dir1/dir2/file.txt")
        im.link("link", "dir1/dir2/file.txt")
    with im.case("RRLINK-002"):
        im.link("abs", "/above/share/doc")
        im.link("root", "/")
    with im.case("RRLINK-003"):
        im.link("l_mix", "../a/./b")
        im.link("l_dot", ".")
        im.link("l_up", "..")
    with im.case("RRLINK-005"):
        im.link("link", "a" * 248 + "b" * 7)
    with im.case("RRLINK-006"):
        im.link("link", "/".join(c * 100 for c in "abc"))
    with im.case("RRLINK-007"):
        im.w("target.txt")
        im.link("link", "target.txt")
    with im.case("RRLINK-008"):
        im.w("caf\u00e9")
        im.link("l1", "caf\u00e9")
    with im.case("ZISOFS-005"):
        im.w("fake.z", 100000)
        im.ops("pack", "fake.z", 15)
    with im.case("SUSP-008"):
        im.w("n" * 200, 0)
    with im.case("SUSP-009"):
        im.many(*[f"{k}" + "n" * 189 + f"{k}" * 10 for k in range(1, 6)])   # another file's area is seen at the end of the name
    with im.case("SUSP-010"):
        im.many(*[f"{k:02}" + "n" * 198 for k in range(1, 41)])


def boot(dl):
    im = dl.Image("iso9660-boot-joliet", [*dl.XORRISO, "--norock", "-J", "-V", "Mixed Case Label 2001", "-input-charset", "utf-8", "-b", "isolinux.bin", "-c", "boot.cat", "-no-emul-boot", "-boot-load-size", "4",
                                          "-eltorito-alt-boot", "-e", "efi.img", "-no-emul-boot"],
                  purpose="the usual boot disc for BIOS and UEFI, with a Joliet tree and no Rock Ridge")
    with im.case("ELTORITO-013", root=True):
        im.w("/isolinux.bin", 8192)
        im.w("/efi.img", 4096)
    for c in ("ELTORITO-006", "ELTORITO-012", "JOLIET-003", "JOLIET-004"):
        im.case(c, root=True)
    with im.case("JOLIET-001"):
        im.w("Read Me - Long Mixed Case Name.Text")
        im.w("Sub Directory/another_File.bin", 900)
    with im.case("JNAME-003"):
        im.w("dir./a.txt")
        im.w("dir", 200)
        im.w("name..", 300)
        im.w("name", 400)
    with im.case("JNAME-004"):
        im.many("\u00e9.txt", "\u03b1\u03b2.txt", "\u0436.txt", "\u4e00.txt", "\u0100.txt", "\u2f00.txt", "\u013b.txt", "\u3b31.txt", "\u012e.txt", "\u015c.txt", size=60)


def sections(dl):
    im = dl.Image("iso9660-sections-small", [*dl.XORRISO, "--norock", "-iso-level", "3"],
                  purpose="files of several sections and interleaved ones, small ones made of a writer's single files by edits of the directory records")

    def join(n, *names):
        """The files of these names are the sections of the first; the names must follow one another in the directory."""
        im.ed("sections", im.at(names[0]), n)
    with im.case("FILE-001"):
        im.w("A.DAT", 4096)
        im.ed("record", im.at("A.DAT"), "size=3000")
    with im.case("FILE-002"):
        im.many("BEYOND.DAT", "DIR.DAT", "ZERO.DAT")
        im.w("F.DAT", 2048)
        im.ed("record", im.at("BEYOND.DAT"), "ext=1000000", "+", "record", im.at("DIR.DAT"), "ext=@" + im.at(), "+", "record", im.at("ZERO.DAT"), "ext=0")
    with im.case("FILE-009"):
        im.w("A.DAT", 4096)
        im.w("B.DAT", 5000)
        im.ed("record", im.at("A.DAT"), "size=3000")
        join(2, "A.DAT")
    with im.case("FILE-011"):
        im.many("A.DAT", "B.DAT", "C.DAT", size=2048)
        im.ed("record", im.at("B.DAT"), "ext=@" + im.at("A.DAT"), "+", "record", im.at("C.DAT"), "ext=@" + im.at("A.DAT"))
        join(2, "A.DAT")
    with im.case("FILE-012"):
        for n, s in zip("ABCDEFGHI", (2048, 2048, 1000, 2048, 2048, 1000, 2048, 2048, 2048)):
            im.w(n + ".DAT", s)
        im.ed("record", im.at("B.DAT"), "size=0", "+", "record", im.at("D.DAT"), "size=0", "+", "record", im.at("I.DAT"), "size=0",
              "+", "sections", im.at("A.DAT"), 3, "+", "sections", im.at("D.DAT"), 3, "+", "sections", im.at("G.DAT"), 3)
    with im.case("FILE-014"):
        im.many(*[f"F{n:03}.DAT" for n in range(102)], size=2048)
        join(102, "F000.DAT")
    with im.case("INTERLEAVE-001"):
        im.w("A.DAT", 10240)
        im.ed("record", im.at("A.DAT"), "unit=1", "gap=1", "size=5000")
    with im.case("INTERLEAVE-002"):
        im.w("A.DAT", 5000)
        im.ed("record", im.at("A.DAT"), "unit=1", "gap=0")
    with im.case("INTERLEAVE-004"):
        im.w("A.DAT", 10240)
        im.w("B.DAT", 2048)
        im.w("C.DAT", 10240)
        im.ed("record", im.at("A.DAT"), "unit=1", "gap=1", "size=6144", "+", "record", im.at("C.DAT"), "unit=2", "gap=1", "size=8192")
        join(3, "A.DAT")


    im = dl.Image("iso9660-sections-out-of-order", [*dl.XORRISO, "--norock", "-no-pad"],
                  purpose="a file whose first section lies in the last block of the volume and whose second lies before it: a sum of the two would leave the volume")
    with im.case("FILE-010", root=True):
        im.many("A.DAT", "B.DAT", "C.DAT", size=2048)
        im.ed("record", "/A.DAT", "ext=@/C.DAT", "+", "record", "/B.DAT", "ext=@/A.DAT", "+", "record", "/C.DAT", "ext=@/B.DAT")
        im.ed("sections", "/A.DAT", 2)


def zisofs(dl):
    im = dl.Image("iso9660-zisofs-v1", [*dl.XORRISO, "-R", "-z"], purpose="files in the stored form of zisofs version 1, packed before the writer ran, which gives them their ZF entries")

    def packed(name, size=0, log2=15, ranges=None):
        im.w(name, size, ranges)
        im.ops("pack", name, log2)
    with im.case("ZISOFS-001"):
        packed("big.txt", 100000)
    with im.case("ZISOFS-002"):
        packed("b64k.txt", 200000, 16)
        packed("b128k.txt", 300000, 17)
    with im.case("ZISOFS-003"):
        packed("hole.txt", ranges="0:32768,65536:32768")
        im.w("end.txt", 32768)
        im.ops("size", "end.txt", 100000)                      # the last block, which is not full, has only zeros too
        im.ops("pack", "end.txt", 15)
    with im.case("ZISOFS-004"):
        im.ops("bytes", "empty.bin", "37e45396c9dbd60700000000040f000014000000")
        im.ops("noise", "noise.bin", 40960, 0, 40960)
        im.ops("pack", "noise.bin", 15)
        im.ops("exact", "exact.bin")
        im.ops("pack", "exact.bin", 15)
    with im.case("ZISOFS-008"):
        im.ops("noise", "mixed.bin", 100000, 32768, 32768)
        im.ops("pack", "mixed.bin", 15)
