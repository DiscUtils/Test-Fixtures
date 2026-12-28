"""The valid images of names, folders, path tables, trees and zisofs version 2. A form that no option gives is an edit of a writer's image."""
import records

DATES = {"E530": "65060f111e0016", "W330": "65060f081e00f2", "W12": "65060f000000d0", "E13": "650610010000" + "34", "E14": "65061002000038"}   # 2001-06-15 12:00:00 UTC, by zone
TWO = ("Mixed Name.txt", "a" * 80 + ".txt")
DIRS = {"PATHTABLE-003": 65535, "PATHTABLE-006": 40000}         # the folder that holds SUB


def images(dl):
    edited(dl)
    names(dl)
    long_names(dl)
    attributes(dl)
    many_folders(dl)
    enhanced(dl)
    joliet(dl)
    trees(dl)
    zisofs(dl)


def edited(dl):
    im = dl.Image("iso9660-plain-edited", [*dl.XORRISO, "--norock", "-iso-level", "3"],
                  purpose="a plain volume whose records and extents get forms that the writer does not make: attribute records, dates, versions, second path tables, records at a sector's end")
    with im.case("DIR-003"):
        im.many(*[f"FL{n:02}.TXT" for n in range(50)])
    with im.case("FILE-003"):
        im.many("A1.DAT", "A2.DAT")
        im.w("B.DAT", 3000)
        im.ed("record", im.at("A1.DAT"), "ext=@" + im.at("B.DAT"), "+", "record", im.at("A2.DAT"), "ext=@" + im.at("B.DAT"))
    with im.case("FILE-005"):
        im.many("A.DAT", "B.DAT", "C.DAT", "LOW.DAT", size=2000)
        im.ed("record", im.at("A.DAT"), "ext=@" + im.at("C.DAT"), "+", "record", im.at("C.DAT"), "ext=@" + im.at("A.DAT"),
              "+", "put", "system area", 20480, 2000, f"copy: the 2000 bytes of the extent of path {im.at('LOW.DAT')} in the plain tree", "+", "record", im.at("LOW.DAT"), "ext=10")
    with im.case("FILE-013"):
        im.many(*[f"A{n:02}.DAT" for n in range(46)])
        im.w("BIG.DAT", 2048)
        im.w("BIH.DAT", 1000)
        im.ed("sections", im.at("BIG.DAT"), 2)
    with im.case("NAME-003"):
        im.w(".ext")
    with im.case("NAME-005"):
        im.w("NAMEA.TXT", 300)
        im.w("NAMEB.TXT", 500)
        im.ed("rename", im.at("NAMEA.TXT"), "NAMEX.TXT;2", "+", "rename", im.at("NAMEB.TXT"), "NAMEX.TXT;1")
    with im.case("NAME-006"):
        im.w("NAME", 300)
        im.w("OTHER.EXT", 400)
        im.ed("rename", im.at("NAME"), "NAME.", "+", "rename", im.at("OTHER.EXT"), "OTHER.EXT")
    with im.case("NAME-015"):
        im.w("A_B.TXT", 300)
        im.w("A_B.TXU", 400)
        im.ed("rename", im.at("A_B.TXU"), "A_B.TXT0;")
    for c, zones in (("TIME-001", ("E530", "W330")), ("TIME-002", ("W12", "E13")), ("TIME-007", ("E14",))):
        with im.case(c):
            im.many(*[z + ".TXT" for z in zones], size=100)
            im.ed(*[w for z in zones for w in ("+", "record", im.at(z + ".TXT"), "date=" + DATES[z])][1:])
    with im.case("TIME-003"):
        im.w("FILE.TXT")
        im.ed("record", im.at("FILE.TXT"), "date=" + "00" * 7)
    with im.case("TIME-008"):
        im.w("FILE.TXT")
        im.ed("record", im.at("FILE.TXT"), "date=00010100000000")
    with im.case("FLAGS-002"):
        im.w("AAA.TXT", 300)
        im.w("AAB.TXT", 500)
        im.ed("record", im.at("AAA.TXT"), "flags=4", "+", "rename", im.at("AAB.TXT"), "AAA.TXT;1")
    with im.case("FLAGS-003"):
        im.ops("xar", "XAR.BIN", 1, 0, 2048, "0=44*2048", )
        x = "extended attribute record of path " + im.at("XAR.BIN") + " in the plain tree"
        im.ed("record", im.at("XAR.BIN"), "xar=1", "size=2048", "flags=24", "+", "put", x, 0, 4, "both16 1000", "+", "put", x, 4, 4, "both16 100", "+", "put", x, 8, 2, "ffff",
              "+", "put", x, 78, 1, "01", "+", "put", x, 80, 4, "both16 2048", "+", "put", x, 84, 32, "20" * 32)
    with im.case("XAR-001"):
        im.ops("xar", "A.DAT", 1, 0, 3000, "0=41*2999", "2999=45")
        im.ed("record", im.at("A.DAT"), "xar=1", "size=3000")
    with im.case("XAR-003"):
        im.ops("xar", "A.DAT", 1, 0, 2048, "0=41*2048")
        im.ops("xar", "B.DAT", 2, 2000, 4096, "0=42*4096")
        im.ops("xar", "C.DAT", 3, 4000, 1000, "0=43*1000")
        im.ed("record", im.at("A.DAT"), "xar=1", "size=2048", "+", "record", im.at("B.DAT"), "xar=2", "size=4096", "+", "record", im.at("C.DAT"), "xar=3", "size=1000", "+", "sections", im.at("A.DAT"), 3)
    with im.case("XAR-004"):
        im.ops("xar", "A.DAT", 1, 0, 1000, "0=41*1000")
        x = "extended attribute record of path " + im.at("A.DAT") + " in the plain tree"
        im.ed("record", im.at("A.DAT"), "xar=1", "size=1000", "date=78050607080900", "+", "put", x, 10, 17, b"1999010203040500".hex() + "00", "+", "put", x, 27, 17, b"2001030405060700".hex() + "00")
    with im.case("INTERLEAVE-003"):
        im.ops("xar", "A.DAT", 1, 0, 8192, "0=70*2048", "2048=61*2048", "4096=71*2048", "6144=62*2048")
        im.ed("record", im.at("A.DAT"), "xar=1", "unit=1", "gap=1", "size=3048")
    # one folder with an attribute record for both cases: what the path tables say of it, then what its records say
    with im.case("DIR-010"):
        im.w("SUB/F.TXT", 900)
        im.ops("xar", "ROOM.DAT", 1, 0, 2048)
        sub, room = im.at("SUB"), im.at("ROOM.DAT")
    with im.case("PATHTABLE-005", root=True):
        im.ed(*[w for t, at in (("little", 2), ("big", 6)) for w in ("+", "put", f"path table record of path {sub} of the path table ({t}-endian)", 1, 1, "01", "+", "put",
              f"path table record of path {sub} of the path table ({t}-endian)", 2, 4, f"copy: the 4 bytes at offset {at} of the directory record of path {room} in the plain tree")][1:])
    with im.case("DIR-010"):
        x = f"extent of path {room} in the plain tree"
        im.ed("put", x, 2048, 2048, f"copy: the 2048 bytes of the extent of path {sub} in the plain tree", "+", "put", x, 2049, 1, "01",
              "+", "put", x, 2050, 8, f"copy: the 8 bytes at offset 2 of the directory record of path {room} in the plain tree", "+", "record", sub, "ext=@" + room, "xar=1", "+", "drop", room)
    # last: the copies are those of the tables as they stay
    with im.case("PATHTABLE-004", root=True):
        im.many("/ROOM/L.DAT", "/ROOM/M.DAT", size=2048)
        rec = lambda n: f"directory record of path /ROOM/{n}.DAT in the plain tree"  # noqa: E731
        im.ed("put", "extent of path /ROOM/L.DAT in the plain tree", 0, 2048, "copy: the 2048 bytes of the path table (little-endian) of the primary descriptor",
              "+", "put", "extent of path /ROOM/M.DAT in the plain tree", 0, 2048, "copy: the 2048 bytes of the path table (big-endian) of the primary descriptor",
              "+", "put", "primary descriptor", 144, 4, "copy: the 4 bytes at offset 2 of the " + rec("L"), "+", "put", "primary descriptor", 152, 4, "copy: the 4 bytes at offset 6 of the " + rec("M"),
              "+", "drop", "/ROOM/L.DAT", "/ROOM/M.DAT")


def names(dl):
    im = dl.Image("iso9660-plain-names", [*dl.MKISOFS, "-iso-level", "3", "-D", "-relaxed-filenames", "-allow-lowercase", "-allow-multidot"],
                  purpose="a plain volume of long and relaxed names, of folders below the eighth level and of a path table longer than a sector")
    with im.case("DIR-006"):
        im.w("D1/D2/D3/D4/D5/D6/D7/D8/D9/F.TXT")
    with im.case("DIR-007", root=True):
        im.w("/" + "/".join(c * 31 for c in "ABCDEFG") + "/" + "H" * 27 + ".TXT")
    with im.case("PATHTABLE-002"):
        im.ops("folders", "", "0000000", "0000199", "D{n}")
    with im.case("NAME-004"):
        im.w("NAME.EXU", 200)
        im.w("OTHER.EXU", 300)
        im.ed("rename", im.at("NAME.EXU"), "NAME.EXT;2", "+", "rename", im.at("OTHER.EXU"), "OTHER.EXT;32767")
    with im.case("NAME-007"):
        im.w("ABCDEFGHIJKLMNOPQRSTUVWXYZ.ABCD")
        im.dir("ABCDEFGHIJKLMNOPQRSTUVWXYZ01234")
    with im.case("NAME-009"):
        im.w("Read Me (1)+x!.Txt", 200)
        im.w("Tail .dat", 300)
    with im.case("NAME-010"):
        im.w("A.TAR.GZ", 200)
        im.w("C;D.TXT", 300)
    with im.case("NAME-011"):
        im.w("MY.DIR/F.TXT", 200)
        im.w("LONGDIRECTORY.V2/F.TXT", 300)
        im.w("ABCDEFGHIJKLMNOPQRSTUVWXYZ0.ABC/F.TXT", 400)
    with im.case("NAME-012"):
        im.w("README.TXT", 200)
        im.w("readme.txt", 300)


def long_names(dl):
    im = dl.Image("iso9660-plain-long-names", [*dl.MKISOFS, "-iso-level", "4", "-input-charset", "iso8859-1", "-output-charset", "iso8859-1"],
                  purpose="names of level 4 without versions, and an enhanced descriptor that names the primary tree")
    with im.case("ENHANCED-002", root=True):
        im.w("/Readme.Txt", 200)
        im.w("/a_very_long_file_name_that_is_well_over_thirty_one_characters.data", 300)
        im.w("/two..dots.tar.gz", 400)
        im.w("/Sub/inner.file", 500)
    with im.case("NAME-008"):
        dl.OK.append(("held-before", "ISO9660-NAME-008", "the writer makes the names up to its own limit; the edit adds the longest one to them"))
        im.w("ABCDEFGHIJKLMNOPQRSTUVWXYZ012345.ABCD", 200)
        im.w("B" * 88 + ".BIN", 300)
        im.w("A" * 203 + ".BIN", 400)
        im.w("C" * 203 + ".BIN", 500)
        im.ed("rename", im.at("C" * 203 + ".BIN"), "C" * 217 + ".BIN")
    with im.case("NAME-013"):
        im.ops("named", "", "636166c3a92e747874=757466380a", "6ee82e747874=65380a", "6ee92e747874=65390a")


def attributes(dl):
    im = dl.Image("iso9660-plain-xa", [*dl.MKISOFS, "-XA", "-hidden", "HIDDEN.TXT", "-hidden", "HDIR", "-volset-seqno", "0"],
                  purpose="every record with CD-ROM XA attributes behind its identifier and the volume number 0; a hidden file and a hidden folder")
    with im.case("DIR-005"):
        im.w("A.TXT", 200)
        im.w("B.TXT", 300)
    with im.case("DIR-008"):
        im.w("A.TXT", 200)
    with im.case("FLAGS-001"):
        im.w("SHOWN.TXT", 200)
        im.w("HIDDEN.TXT", 300)
        im.w("HDIR/INNER.TXT", 400)


def many_folders(dl):
    im = dl.Image("iso9660-dirs-65536", [*dl.XORRISO, "--norock", "-no-pad"], purpose="more folders than a path table can number, and one below a folder whose number has the high bit of 16")
    with im.case("PATHTABLE-003", root=True):
        im.ops("folders", "/", "0000000", "0065535", "D{n}")
        im.do("mkdir", f"@/D{DIRS['PATHTABLE-003']:07}/SUB")
    with im.case("PATHTABLE-006", root=True):
        im.do("mkdir", f"@/D{DIRS['PATHTABLE-006']:07}/SUB")


def enhanced(dl):
    def five(im):
        im.w("/a_very_long_file_name_that_is_well_over_thirty_one_characters.data", 200)
        im.w("/two..dots.lower.case.txt", 300)
        im.w("/report;1", 400)
        im.w("/trailing.", 500)
        im.w("/Mixed.Dir/inner.txt", 600)
    im = dl.Image("iso9660-enhanced-own", [*dl.XORRISO, "--norock", "-iso-level", "4"], purpose="an enhanced descriptor with a tree of its own")
    with im.case("ENHANCED-001", root=True):
        five(im)
    with im.case("ENHANCED-003", root=True):
        im.w("/" + "f" * 203 + ".txt", 200)
        im.w("/" + "d" * 207 + "/x.txt", 300)
    im = dl.Image("iso9660-enhanced-version-1", [*dl.XORRISO, "--norock", "-iso-level", "4"], purpose="an enhanced descriptor of file structure version 1, as an old release of xorriso wrote it")
    with im.case("ENHANCED-004", root=True):
        five(im)
        im.ed("put", "enhanced descriptor", 881, 1, "01")


def joliet(dl):
    im = dl.Image("iso9660-joliet-versions", ["xorriso", "-no_rc", "-compliance", "only_iso_version_off:no_j_force_dots_off", "-as", "mkisofs", "-J", "--norock"],
                  purpose="a Joliet tree whose file names have the version and the dot before it")
    with im.case("JNAME-001"):
        im.w("README.TXT", 200)
        im.w("SUB/DATA.BIN", 300)
    with im.case("JNAME-002"):
        im.w("README", 200)
        im.w("NOTES.TXT", 300)
    with im.case("JNAME-006"):
        im.w("N" * 60 + ".data", 200)
        im.w("d" * 64 + "/x.txt", 300)

    im = dl.Image("iso9660-joliet-long", [*dl.XORRISO, "--norock", "-J", "-D", "-joliet-long", "-joliet-utf16", "-input-charset", "utf-8"],
                  purpose="a Joliet tree of names and paths longer than its document allows, and of characters outside the Basic Plane")
    with im.case("JNAME-005"):
        im.w("smile-\U0001f600.txt", 200)
        im.w("\U0002000b.txt", 300)
    with im.case("JNAME-007"):
        im.w("L" * 90 + ".data", 200)
        im.w("M" * 99 + ".txt", 300)
        im.w("d" * 100 + "/x.txt", 400)
    with im.case("JNAME-008"):
        im.w("CJK.txt", 200)
        im.ed("rename", "joliet:" + im.at("CJK.txt"), "hex:" + "4e00" * 99 + ".txt".encode("utf-16-be").hex())
    with im.case("JNAME-009"):
        im.w("/".join(f"deep-directory-with-a-name-of-fifty-nine-characters-level-{n:02}" for n in range(1, 11)) + "/deep-file.txt", 200)
    with im.case("JNAME-011"):
        im.w("M" * 99 + ".txt", 200)
        im.w("N.txt", 300)
        im.ed("rename", "joliet:" + im.at("M" * 99 + ".txt"), "M" * 106 + ".txt")
    with im.case("DIR-011"):
        im.w("D/F.TXT", 200)
        im.w("R.TXT", 300)

    im = dl.Image("iso9660-joliet-bsdtar", ["bsdtar", "--format", "iso9660", "--options", "!rockridge,joliet", "-cf", "$IMG", "-C", "$SRC", "."],
                  purpose="a Joliet name that its writer cut in the middle of a surrogate pair")
    with im.case("JNAME-010"):
        im.w("a" * 63 + "\U0001f600.txt")

    im = dl.Image("iso9660-joliet-level1", [*dl.MKISOFS, "-J", "-ucs-level", "1"], purpose="a Joliet descriptor of level 1")
    with im.case("JOLIET-002", root=True):
        im.w("/Mixed Case Long Name.Text")
    im = dl.Image("iso9660-tree-hidden", [*dl.MKISOFS, "-J", "-hide", "onlyjoliet.txt", "-hide", "jolietdir", "-hide-joliet", "onlyplain.txt", "-hide-joliet", "plaindir"],
                  purpose="a Joliet tree and a primary tree that hold different files")
    with im.case("TREE-006"):
        for n, name in enumerate(("both.txt", "onlyjoliet.txt", "onlyplain.txt", "jolietdir/j.txt", "plaindir/p.txt"), 1):
            im.w(name, 100 * n)


def trees(dl):
    def two(im):
        im.w("/" + TWO[0], 200)
        im.w("/" + TWO[1], 300)

    def record(im, cid, k=0):
        """The edits of the record's route: its base is made as it says, so its places hold."""
        r = records.load()["ISO9660-" + cid]
        im.ed(*records.edits(cid, k, records.routes(r)[k]))
    im = dl.Image("iso9660-tree-joliet-enhanced", [*dl.XORRISO, "--norock", "-J", "-iso-level", "4"], purpose="a Joliet and an enhanced tree without Rock Ridge")
    with im.case("TREE-002", root=True):
        two(im)
    im = dl.Image("iso9660-tree-other-set", [*dl.MKISOFS, "-J"], purpose="a supplementary descriptor without an escape sequence, which is neither Joliet nor enhanced")
    with im.case("TREE-003", root=True):
        im.w("/lower_case_long_name.txt", 200)
        im.w("/sub/inner.txt", 300)
        record(im, "TREE-003")
    im = dl.Image("iso9660-tree-other-set-first", [*dl.MKISOFS, "-iso-level", "4", "-J"], purpose="a supplementary descriptor of another character set in front of the Joliet one")
    with im.case("TREE-004", root=True):
        two(im)
        record(im, "TREE-004", 1)
    im = dl.Image("iso9660-tree-unknown-extension", [*dl.MKISOFS, "-R", "-J"], purpose="a primary tree with the entries of an extension that is not Rock Ridge, and a Joliet tree")
    with im.case("TREE-005", root=True):
        two(im)
        record(im, "TREE-005")
    im = dl.Image("iso9660-tree-root-empty", [*dl.MKISOFS, "-R", "-J", "-hide", "a.txt", "-hide", "b.txt", "-hide", "sub"], purpose="a Rock Ridge tree with nothing in it beside a Joliet tree with files")
    with im.case("TREE-007", root=True):
        im.w("/a.txt", 200)
        im.w("/b.txt", 300)
        im.w("/sub/c.txt", 400)
    im = dl.Image("iso9660-tree-joliet-below", [*dl.MKISOFS, "-R", "-J"], purpose="a Rock Ridge and Joliet disc whose Joliet root lies below the primary one")
    with im.case("TREE-008", root=True):
        two(im)
        record(im, "TREE-008")
    im = dl.Image("iso9660-tree-joliet-first", [*dl.XORRISO, "-J"], purpose="the Joliet descriptor in front of the primary one, whose tree has Rock Ridge")
    with im.case("TREE-009", root=True):
        two(im)
        im.do("chmod", "0640", "@/" + TWO[0])
        im.do("chown", "1000:1000", "@/" + TWO[0])
        im.link("/link", TWO[0])
        im.w("/sub/inner.txt", 400)
        record(im, "TREE-009")


def zisofs(dl):
    by_magic = ["xorriso", "-no_rc", "-outdev", "stdio:$IMG", "-rockridge", "on", "-zisofs", "by_magic=v2:susp_z2=off", "-map", "$SRC", "/", "-commit"]
    im = dl.Image("iso9660-zisofs-v2", by_magic, purpose="files in the stored form of zisofs version 2, packed before the writer ran, which gives them their entries")

    def packed(name, size, log2, how="PZ", ranges=None):
        im.w(name, size, ranges)
        im.ops("pack", name, log2, *([how] if how else []))
    with im.case("ZISOFS-006"):
        dl.OK.append(("held-before", "ISO9660-ZISOFS-006", "the first file has the one signature of version 2 from the writer; the edit gives the second file the other"))
        packed("zf.txt", 200000, 17)
        packed("z2.txt", 210000, 17)
        im.ed("put", f"system use entry ZF of path {im.at('z2.txt')}", 0, 2, b"Z2".hex())
    with im.case("ZISOFS-009"):
        for log2 in (18, 19, 20):
            packed(f"log{log2}.txt", 2500000, log2)
    with im.case("ZISOFS-010"):
        for how in ("XZ", "ZD", "B2"):
            packed(how.lower() + ".bin", 40000, 15, how)
    im = dl.Image("iso9660-zisofs-huge", by_magic, purpose="zisofs files whose sizes need the high bit of 32, or more than 32: zeros without a stored byte but for the last block")
    with im.case("ZISOFS-011"):
        packed("big.bin", 0, 15, None, "2147483648:4096")
    with im.case("ZISOFS-007"):
        packed("huge.bin", 0, 17, "PZ", "4294967296:4096")
