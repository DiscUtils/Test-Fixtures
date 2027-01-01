"""Valid images of Rock Ridge and SUSP: names, attributes, links, relocated directories and the entries' own places. The editor gives what no writer here records."""
import calendar

T = lambda y, mo, d: calendar.timegm((y, mo, d, 12, 0, 0))     # noqa: E731
FREE = 150                                                     # a block in the zeros that the writer puts behind the files


def dot_dot(dl):
    im = dl.Image("iso9660-dmg-rrattr-026", ["mkisofs", "-quiet", "-R", "-rrip110"], purpose="A '..' record two levels below the root holds the grandparent's mode, owner and times, as libisofs before 1.5.8 wrote it: reads as valid")
    with im.case("ISO9660-DMG-RRATTR-026", folder="RRATTR026"):
        im.w("a/b/f.txt")
        for n, who, mode in (("a", "1000:100", "0750"), ("a/b", "2000:2000", "0700")):
            im.do("chown", who, "@" + n)
            im.do("chmod", mode, "@" + n)
        im.time("a", T(2002, 2, 2))
        im.time("a/b", T(2003, 3, 3))
        up = im.at("a/b/..")
        for sig, n in (("PX", 36), ("TF", 26)):
            im.ed("put", f"system use entry {sig} of path {up}", 0, n, f"copy: the {n} bytes of system use entry {sig} of path {im.at('.')}")


def images(dl):
    dot_dot(dl)
    mkisofs(dl)
    fields(dl)
    areas(dl)
    extensions(dl)
    long_times(dl)
    version_1_12(dl)
    relocated(dl)
    prefixes(dl)
    makefs(dl)
    bsdtar(dl)


def hexed(text):
    return text.encode().hex()


def stamps(*days):
    """7-byte stamps at noon, no offset."""
    return "".join(f"{y - 1900:02x}{m:02x}{d:02x}0c000000" for y, m, d in days)


def deep(im, *names, first=2, last=8, k="d"):
    """A folder at the ninth level, counting the root, inside the case's folder, and files in it."""
    p = "/".join(f"{k}{n}" for n in range(first, last + 1))
    for n in names or ("FILE.TXT",):
        im.w(f"{p}/{n}")
    return p


def twins(im):
    a, b = ("/".join([x, *(f"d{n}" for n in range(3, 8)), "same"]) for x in "ab")
    im.w(a + "/e1/e2/e3/e4/e5/e6/file.txt", 300)
    im.w(b + "/bfile.txt", 400)


def mkisofs(dl):
    im = dl.Image("iso9660-val-rock-mkisofs", [*dl.MKISOFS, "-R"], env={"TZ": "EST5"},
                  purpose="a Rock Ridge disc of mkisofs, made west of Greenwich: hard links, devices, folders too deep for ISO 9660, links with empty components")
    with im.case("ISO9660-VAL-RRATTR-006"):
        im.w("a.txt")
        im.do("ln", "@a.txt", "@b.txt")
    with im.case("ISO9660-VAL-RRATTR-008"):
        im.do("mknod", "@null", "c", "1", "3")
        im.do("mknod", "@sda", "b", "8", "1")
    with im.case("ISO9660-VAL-RRATTR-014"):
        im.w("a.txt")
        im.w("b.txt", 800)
        im.time("a.txt", T(1960, 6, 15))
        im.time("b.txt", T(2050, 6, 15))
    with im.case("ISO9660-VAL-RRATTR-016"):
        im.do("mknod", "@wide", "c", "4", "300")
    with im.case("ISO9660-VAL-SYMLINK-004"):
        im.link("mid", "a//b")
        im.link("trail", "a/b/")
    with im.case("ISO9660-VAL-RRNAME-008"):
        im.w("Mixed Name.txt")
        im.dir("sub")
        im.link("link", "target")
    with im.case("ISO9660-VAL-RELOC-001"):
        p = deep(im)
        im.do("chmod", "0750", "@" + p)
        im.do("chown", "1000:100", "@" + p)
    with im.case("ISO9660-VAL-RELOC-005"):
        deep(im)
    with im.case("ISO9660-VAL-RELOC-006"):
        twins(im)
    with im.case("ISO9660-VAL-RELOC-007"):
        deep(im, *[f"f{n:02}" for n in range(40)])
    with im.case("ISO9660-VAL-DIR-009"):
        deep(im, "F.TXT", k="Z")


def fields(dl):
    im = dl.Image("iso9660-val-rock-fields-edited", [*dl.MKISOFS, "-R", "-rrip110"],
                  purpose="Rock Ridge entries that the documents allow and no writer here records, one folder for each")
    with im.case("ISO9660-VAL-RRATTR-006"):
        im.w("a.txt")
        im.do("ln", "@a.txt", "@b.txt")
    with im.case("ISO9660-VAL-RRATTR-011"):
        im.w("a.txt")
        im.ed("use", im.at("a.txt"), "RR", "NM", "PX", "TF:0c" + stamps((2003, 3, 3), (2004, 4, 4)), "+", "record", im.at("a.txt"), "date=" + stamps((2000, 1, 1)))
    with im.case("ISO9660-VAL-RRATTR-012"):
        im.w("a.txt")
        im.ed("use", im.at("a.txt"), "RR", "NM", "PX", "TF:7f" + stamps(*((2000 + n, n, n) for n in range(1, 8))))
    with im.unnamed("RRATTR017"):
        im.w("a.txt")
        im.time("a.txt", T(2002, 2, 2), T(2003, 3, 3))
        im.ed("put", "TF stamps of path " + im.at("a.txt"), 0, 7, "00" * 7)
    with im.case("ISO9660-VAL-RRATTR-017"):
        im.do("mknod", "@null", "c", "1", "3")
        im.ed("use", im.at("null"), "RR", "PN", "NM", "PX", "TF")
    with im.case("ISO9660-VAL-RRATTR-018"):
        im.w("a.txt")
        im.ed("use", im.at("a.txt"), "RR", "TF:02" + stamps((2001, 2, 3)), "TF:04" + stamps((2002, 3, 4)), "NM", "PX")
    with im.unnamed("RRATTR021"):
        im.w("a/b/f.txt")
        for n, who, mode in (("a", "1000:100", "0750"), ("a/b", "2000:2000", "0700")):
            im.do("chown", who, "@" + n)
            im.do("chmod", mode, "@" + n)
        im.time("a", T(2002, 2, 2))
        im.time("a/b", T(2003, 3, 3))
        up = im.at("a/b/..")
        for sig, n in (("PX", 36), ("TF", 26)):
            im.ed("put", f"system use entry {sig} of path {up}", 0, n, f"copy: the {n} bytes of system use entry {sig} of path {im.at('.')}")
    with im.case("ISO9660-VAL-SYMLINK-004"):
        im.link("mid", "a/b")
        im.ed("use", im.at("mid"), "RR", "NM", "PX", "SL:00" "000161" "0800" "000162", "TF")
    with im.case("ISO9660-VAL-SYMLINK-009"):
        im.w("a.txt", 7)
        im.ed("use", im.at("a.txt"), "RR:8d", "NM", "PX", "SL:000013" + hexed("not-a-link-just-txt"), "TF")
    with im.case("ISO9660-VAL-RRNAME-002"):
        im.w("Long Mixed-Case Name.txt")
        im.w("other-file.txt", 600)
        im.do("chmod", "0640", "@Long Mixed-Case Name.txt")
        im.ed("use", im.at("Long Mixed-Case Name.txt"), "RR:81", "PX", "TF")
    with im.case("ISO9660-VAL-RRNAME-010"):
        im.w("Long Mixed-Case Name.txt")
        im.do("chmod", "0640", "@Long Mixed-Case Name.txt")
        im.dir("sub")
        im.link("link", "target")
        im.ed("put", "system use entry RR of path " + im.at("Long Mixed-Case Name.txt"), 4, 1, "81", "+", "put", "system use entry RR of path " + im.at("link"), 4, 1, "89")
    # a PD between the entries of a record: no case asks for it, and the disc holds it
    with im.unnamed("SUSP006"):
        im.w("Subject Name.txt")
        im.do("chmod", "0640", "@Subject Name.txt")
        im.ed("use", im.at("Subject Name.txt"), "RR", "PD:" + "00" * 22, "NM", "PX", "TF")
    with im.case("ISO9660-VAL-SUSP-016"):
        im.w("Long Mixed-Case Name.txt")
        im.do("chmod", "0640", "@Long Mixed-Case Name.txt")
        im.ed("use", im.at("Long Mixed-Case Name.txt"), "AA.2:" + hexed("TEXTunix") + "0000", "RR", "NM", "PX", "TF")
    with im.case("ISO9660-VAL-FILE-015"):
        im.w("BigFileWithLongName.1", 4096)
        im.w("BigFileWithLongName.2", 2500)
        for n in "12":
            im.do("chmod", "0640", "@BigFileWithLongName." + n)
        one, two = (im.at("BigFileWithLongName." + n) for n in "12")
        im.ed("put", "system use entry TF of path " + two, 0, 26, "copy: the 26 bytes of system use entry TF of path " + one, "then", "use", two, "RR", "nm:BigFileWithLongName.1", "PX", "TF",
              "then", "sections", one, 2)


def areas(dl):
    im = dl.Image("iso9660-val-susp-areas-edited", [*dl.XORRISO, "-R"], purpose="continuation areas in places and orders that the documents allow and no writer here uses")
    first = "NM:01" + hexed("n" * 100)
    with im.case("ISO9660-VAL-SUSP-010"):
        im.w("name")
        im.ed("use", im.at("name"), "PX", "TF", first, "CE", "NM:01" + hexed("xyz"), "--", f"{FREE}+0", "NM:00" + hexed("n" * 54))
    with im.case("ISO9660-VAL-SUSP-011"):
        im.w("name")
        chain = [w for k in range(30) for w in ("--", f"{FREE + 1}+{28 * k}")]
        im.ed("use", im.at("name"), "PX", "TF", first, *chain, "--", f"{FREE + 1}+840", "NM:00" + hexed("tail"))
    with im.case("ISO9660-VAL-SUSP-012"):
        im.w("name")
        im.ed("use", im.at("name"), "PX", "TF", first, "--", "1+0", "NM:00" + hexed("tail"))
    with im.case("ISO9660-VAL-SUSP-013"):
        im.link("l", "a" * 200)
        im.ed("use", im.at("l"), "PX", "TF", "NM", "--", f"{FREE + 2}+1841", "SL")


def extensions(dl):
    def disc(slug, purpose, *words):
        return dl.Image(slug, ["xorriso", "-no_rc", "-compliance", ":".join(words), "-xattr", "on", "-as", "mkisofs", "-R"], purpose=purpose)

    def file(im, name):
        im.w(name)
        im.do("chmod", "0640", "@" + name)
        im.do("setfattr", "-n", "user.comment", "-v", "hello", "@" + name)
    im = disc("iso9660-val-susp-two-extensions", "Rock Ridge and AAIP on one disc, each announced and selected by ES, with entries of AAIP between those of Rock Ridge", "rrip_tf_long", "aaip_susp_1_12")
    with im.case("ISO9660-VAL-SUSP-004", root=True):
        file(im, "/Long Mixed-Case Name.txt")

    im = disc("iso9660-val-susp-foreign-first", "an extension that no reader knows, announced before Rock Ridge, whose entries have a Rock Ridge signature", "aaip_susp_1_12")
    with im.case("ISO9660-VAL-SUSP-004", root=True):
        file(im, "/zz foreign.txt")
    with im.case("ISO9660-VAL-SUSP-019", root=True):
        im.ed("use", "/.", "SP", "ES:01", "PX", "TF", "--", f"{FREE}+0", "ER#2", "ER", "ES:00", "AL", "+", "use", "/..", "ES:01", "PX", "TF",
              "+", "use", "/zz foreign.txt", "ES:01", "PX", "TF", "NM", "ES:00", "NM:00" + hexed("F" * 17),
              "then", "put", "system use entry ER (occurrence 1) of path /.", 8, 9, hexed("TEST_0001"))


def long_times(dl):
    im = dl.Image("iso9660-val-rock-long-times", ["xorriso", "-no_rc", "-compliance", "rrip_tf_long:always_gmt_off", "-xattr", "on", "-outdev", "stdio:$IMG", "-rockridge", "on", "-map", "$SRC", "/",
                                              "-alter_date", "m", "2200.06.15.210000", "/RRATTR013/a.txt", "--", "-alter_date", "m", "1850.06.15.210000", "/RRATTR013/b.txt", "--", "-alter_date", "m", "2200.06.15.210000", "/SUSP005/a.txt", "--", "-commit"],
                  env={"TZ": "JST-9"}, purpose="time stamps of 17 bytes: years that 7 bytes cannot hold, offsets east and west, a date not specified")
    with im.case("ISO9660-VAL-RRATTR-013"):
        im.w("a.txt")
        im.w("b.txt", 800)
    with im.case("ISO9660-VAL-SUSP-005"):
        im.w("a.txt")
        im.do("setfattr", "-n", "user.comment", "-v", "hello", "@a.txt")
    with im.unnamed("RRATTR018"):
        im.w("a.txt")
        im.ed("put", "TF stamps of path " + im.at("a.txt"), 0, 17, "30" * 16 + "00")
    with im.case("ISO9660-VAL-RRATTR-020"):
        dl.OK.append(("held-before", "ISO9660-VAL-RRATTR-020", "the writer makes the form with one offset, and the edit gives a second file one of the other sign"))
        im.w("east.txt")
        im.w("west.txt", 800)
        im.ed("put", "TF stamps of path " + im.at("west.txt"), 0, 17, hexed("2001061507000000") + "ec")


def version_1_12(dl):
    im = dl.Image("iso9660-val-rock-version-1-12", ["xorriso", "-no_rc", "-compliance", "new_rr", "-hardlinks", "on", "-as", "mkisofs", "-R"],
                  purpose="Rock Ridge 1.12 as xorriso writes it")
    im.case("ISO9660-VAL-SUSP-003", root=True)
    with im.case("ISO9660-VAL-RRNAME-007"):
        im.w("sub/a.txt")
    with im.case("ISO9660-VAL-RRATTR-002"):
        im.w("a.txt")
        im.do("chmod", "0640", "@a.txt")
        im.do("chown", "1000:100", "@a.txt")
    with im.case("ISO9660-VAL-RRATTR-016"):
        im.do("mknod", "@wide", "c", "4", "300")


def relocated(dl):
    im = dl.Image("iso9660-val-rock-relocated", [*dl.XORRISO, "-R", "-rr_reloc_dir", "rr_moved"], purpose="relocated directories in a folder of the user's that was empty and stays listed")
    im.dir("/rr_moved")
    with im.case("ISO9660-VAL-RELOC-002"):
        p = deep(im)
        im.do("chmod", "0750", "@" + p)
        im.do("chown", "1000:100", "@" + p)
        at, moved = im.at(p), "/rr_moved/d8"
        im.ed("put", "system use entry PX of path " + at, 4, 8, "both32 0x8180", "+", "put", "system use entry PX of path " + at, 20, 8, "both32 1234",
              "+", "put", "recording date and time of path " + at, 0, 7, "46010100000000",
              "+", "put", "system use entry PX of path " + moved, 4, 8, "both32 0x41C0", "+", "put", "system use entry PX of path " + moved, 20, 8, "both32 4321")
    with im.case("ISO9660-VAL-RELOC-003", root=True, elsewhere="the relocation directory is one for the whole disc"):
        im.w("/RRRELOC003/e2/e3/e4/e5/e6/e7/e8/FILE.TXT")

    im = dl.Image("iso9660-val-rock-relocated-same", [*dl.XORRISO, "-R", "-rr_reloc_dir", "rr_moved"],
                  purpose="relocated directories of one name, to which xorriso gives one identifier, out of order, and one that holds another")
    with im.case("ISO9660-VAL-RELOC-006"):
        twins(im)

    im = dl.Image("iso9660-val-rock-relocated-root", ["xorriso", "-no_rc", "-compliance", "deep_paths_off:rec_mtime_off", "-outdev", "stdio:$IMG", "-rockridge", "on", "-map", "$SRC", "/", "-commit"],
                  purpose="a relocated directory in the root itself, beside the user's files")
    with im.case("ISO9660-VAL-RELOC-004", root=True):
        im.w("/KEEP.TXT")
        im.w("/d1/d2/d3/d4/d5/d6/d7/d8/FILE.TXT", 800)
    with im.case("ISO9660-VAL-RRATTR-010"):
        im.w("a.txt")
        im.time("a.txt", T(2002, 2, 2), T(2003, 3, 3))


def prefixes(dl):
    im = dl.Image("iso9660-val-rock-xa", [*dl.MKISOFS, "-XA", "-R"], purpose="a CD-ROM XA disc: an XA record before the entries of every directory record")
    with im.case("ISO9660-VAL-SUSP-002", root=True):
        im.w("/" + "n" * 200)
        im.w("/sub/Long Mixed-Case Name.txt", 800)
        im.do("chmod", "0640", "@/sub/Long Mixed-Case Name.txt")

    im = dl.Image("iso9660-val-rock-prefix-no-xa", [*dl.MKISOFS, "-XA", "-R"], purpose="fourteen bytes of no meaning before the entries of every record but the root's own, which the documents leave out")
    with im.case("ISO9660-VAL-SUSP-002", root=True):
        im.w("/Long Mixed-Case Name.txt")
        im.do("chmod", "0640", "@/Long Mixed-Case Name.txt")
        im.do("chown", "1000:100", "@/")
        im.do("chmod", "0751", "@/")
        dl.OK.append(("held-before", "ISO9660-VAL-SUSP-002", "the writer makes the form of an XA disc, which the edit turns into that of another disc"))
        none = "raw:" + "00" * 14
        im.ed("use", "/.", "SP", "RR", "PX", "TF", "--", "100+0", "ER", "+", "use", "/..", none, "RR", "PX", "TF", "+", "use", "/Long Mixed-Case Name.txt", none, "RR", "NM", "PX", "TF",
              "+", "put", "primary descriptor", 1024, 8, "00" * 8)

    im = dl.Image("iso9660-val-session-xa", [*dl.MKISOFS, "-R", "-o", "$IMG", "$SRC/one"], start=1000, mount=["sbsector=1000"],
                  purpose="a last session with XA records whose folder names a file of the first session, which has none")
    with im.case("ISO9660-VAL-SUSP-018", root=True):
        im.w("/one/Old Long Name.txt")
        im.w("/two/New Long Name.txt", 800)
        im.do("chmod", "0640", "@/one/Old Long Name.txt")
        im.do("chmod", "0600", "@/two/New Long Name.txt")
        im.host("mkisofs", "-quiet", "-XA", "-R", "-M", "$IMG", "-C", "0,1000", "-o", "$OTHER", "$SRC/two")
        im.ed("append", "$OTHER", 1000)

def makefs(dl):
    im = dl.Image("iso9660-val-rock-makefs", [*dl.MAKEFS, "-o", "rockridge,archimedes"],
                  purpose="Rock Ridge as makefs writes it: continuation areas across blocks and far from their location, ST before bytes of another system, names without NM")
    im.case("ISO9660-VAL-SUSP-003", root=True)
    with im.case("ISO9660-VAL-SUSP-006"):
        im.w("subject,fff")
        im.w("zebra second.txt", 800)
        im.do("chmod", "0640", "@zebra second.txt")
    with im.case("ISO9660-VAL-SUSP-014"):
        for n in range(1, 21):
            im.link(f"l{n:02}", "a" * 200)
    with im.case("ISO9660-VAL-SUSP-015"):
        for n in range(1, 4):
            im.link(f"l{n:02}", "b" * 200)
    with im.case("ISO9660-VAL-SUSP-017"):
        im.w("n" * 200 + ",fff")
    with im.case("ISO9660-VAL-RRNAME-002"):
        im.w("DOCS/readme.txt")
    with im.case("ISO9660-VAL-SYMLINK-007"):
        im.w("target.txt")
        im.link("link", "target.txt")


def bsdtar(dl):
    im = dl.Image("iso9660-val-rock-bsdtar", ["bsdtar", "-cf", "$IMG", "--format=iso9660", "--options", "!joliet", "@$SRC/in.tar"],
                  purpose="Rock Ridge as libarchive writes it: a name longer than a program's 255 bytes, and only the times that are known")
    im.case("ISO9660-VAL-RRNAME-009", root=True)
    im.case("ISO9660-VAL-RRATTR-011", root=True)
    im.ops("pax", "/in.tar", "RRNAME009/" + "a" * 256 + "=mtime:992606400", "RRATTR011/m.txt=mtime:1012651200", f"RRATTR011/b.txt=mtime:1012651200,LIBARCHIVE.creationtime:{T(2001, 1, 1)}")
