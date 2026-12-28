"""Valid images of Rock Ridge and SUSP: names, attributes, links, relocated directories and the entries' own places. The editor gives what no writer here records."""
import calendar

T = lambda y, mo, d: calendar.timegm((y, mo, d, 12, 0, 0))     # noqa: E731
FREE = 150                                                     # a block in the zeros that the writer puts behind the files


def images(dl):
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
    im = dl.Image("iso9660-rock-mkisofs", [*dl.MKISOFS, "-R"], env={"TZ": "EST5"},
                  purpose="a Rock Ridge disc of mkisofs, made west of Greenwich: hard links, devices, folders too deep for ISO 9660, links with empty components")
    with im.case("RRATTR-006"):
        im.w("a.txt")
        im.do("ln", "@a.txt", "@b.txt")
    with im.case("RRATTR-008"):
        im.do("mknod", "@null", "c", "1", "3")
        im.do("mknod", "@sda", "b", "8", "1")
    with im.case("RRATTR-014"):
        im.w("a.txt")
        im.w("b.txt", 800)
        im.time("a.txt", T(1960, 6, 15))
        im.time("b.txt", T(2050, 6, 15))
    with im.case("RRATTR-016"):
        im.do("mknod", "@wide", "c", "4", "300")
    with im.case("RRLINK-004"):
        im.link("mid", "a//b")
        im.link("trail", "a/b/")
    with im.case("RRNAME-008"):
        im.w("Mixed Name.txt")
        im.dir("sub")
        im.link("link", "target")
    with im.case("RRRELOC-001"):
        p = deep(im)
        im.do("chmod", "0750", "@" + p)
        im.do("chown", "1000:100", "@" + p)
    with im.case("RRRELOC-005"):
        deep(im)
    with im.case("RRRELOC-006"):
        twins(im)
    with im.case("RRRELOC-007"):
        deep(im, *[f"f{n:02}" for n in range(40)])
    with im.case("DIR-009"):
        deep(im, "F.TXT", k="Z")


def fields(dl):
    im = dl.Image("iso9660-rock-fields-edited", [*dl.MKISOFS, "-R", "-rrip110"],
                  purpose="Rock Ridge entries that the documents allow and no writer here records, one folder for each")
    with im.case("RRATTR-006"):
        im.w("a.txt")
        im.do("ln", "@a.txt", "@b.txt")
    with im.case("RRATTR-011"):
        im.w("a.txt")
        im.ed("use", im.at("a.txt"), "RR", "NM", "PX", "TF:0c" + stamps((2003, 3, 3), (2004, 4, 4)), "+", "record", im.at("a.txt"), "date=" + stamps((2000, 1, 1)))
    with im.case("RRATTR-012"):
        im.w("a.txt")
        im.ed("use", im.at("a.txt"), "RR", "NM", "PX", "TF:7f" + stamps(*((2000 + n, n, n) for n in range(1, 8))))
    with im.case("RRATTR-017"):
        im.w("a.txt")
        im.time("a.txt", T(2002, 2, 2), T(2003, 3, 3))
        im.ed("put", "TF stamps of path " + im.at("a.txt"), 0, 7, "00" * 7)
    with im.case("RRATTR-019"):
        im.do("mknod", "@null", "c", "1", "3")
        im.ed("use", im.at("null"), "RR", "PN", "NM", "PX", "TF")
    with im.case("RRATTR-020"):
        im.w("a.txt")
        im.ed("use", im.at("a.txt"), "RR", "TF:02" + stamps((2001, 2, 3)), "TF:04" + stamps((2002, 3, 4)), "NM", "PX")
    with im.case("RRATTR-021"):
        im.w("a/b/f.txt")
        for n, who, mode in (("a", "1000:100", "0750"), ("a/b", "2000:2000", "0700")):
            im.do("chown", who, "@" + n)
            im.do("chmod", mode, "@" + n)
        im.time("a", T(2002, 2, 2))
        im.time("a/b", T(2003, 3, 3))
        up = im.at("a/b/..")
        for sig, n in (("PX", 36), ("TF", 26)):
            im.ed("put", f"system use entry {sig} of path {up}", 0, n, f"copy: the {n} bytes of system use entry {sig} of path {im.at('.')}")
    with im.case("RRLINK-004"):
        im.link("mid", "a/b")
        im.ed("use", im.at("mid"), "RR", "NM", "PX", "SL:00" "000161" "0800" "000162", "TF")
    with im.case("RRLINK-009"):
        im.w("a.txt", 7)
        im.ed("use", im.at("a.txt"), "RR:8d", "NM", "PX", "SL:000013" + hexed("not-a-link-just-txt"), "TF")
    with im.case("RRNAME-002"):
        im.w("Long Mixed-Case Name.txt")
        im.w("other-file.txt", 600)
        im.do("chmod", "0640", "@Long Mixed-Case Name.txt")
        im.ed("use", im.at("Long Mixed-Case Name.txt"), "RR:81", "PX", "TF")
    with im.case("RRNAME-010"):
        im.w("Long Mixed-Case Name.txt")
        im.do("chmod", "0640", "@Long Mixed-Case Name.txt")
        im.dir("sub")
        im.link("link", "target")
        im.ed("put", "system use entry RR of path " + im.at("Long Mixed-Case Name.txt"), 4, 1, "81", "+", "put", "system use entry RR of path " + im.at("link"), 4, 1, "89")
    with im.case("SUSP-006"):
        im.w("Subject Name.txt")
        im.do("chmod", "0640", "@Subject Name.txt")
        im.ed("use", im.at("Subject Name.txt"), "RR", "PD:" + "00" * 22, "NM", "PX", "TF")
    with im.case("SUSP-017"):
        im.w("Long Mixed-Case Name.txt")
        im.do("chmod", "0640", "@Long Mixed-Case Name.txt")
        im.ed("use", im.at("Long Mixed-Case Name.txt"), "AA.2:" + hexed("TEXTunix") + "0000", "RR", "NM", "PX", "TF")
    with im.case("FILE-015"):
        im.w("BigFileWithLongName.1", 4096)
        im.w("BigFileWithLongName.2", 2500)
        for n in "12":
            im.do("chmod", "0640", "@BigFileWithLongName." + n)
        one, two = (im.at("BigFileWithLongName." + n) for n in "12")
        im.ed("put", "system use entry TF of path " + two, 0, 26, "copy: the 26 bytes of system use entry TF of path " + one, "then", "use", two, "RR", "nm:BigFileWithLongName.1", "PX", "TF",
              "then", "sections", one, 2)
    with im.case("FILE-016"):
        for n, size, mode, day in (("A.DAT", 2048, "0640", T(2001, 2, 3)), ("B.DAT", 1500, "0600", T(2002, 3, 4)), ("C.DAT", 2048, "0640", T(2001, 2, 3)), ("D.DAT", 1200, "0600", T(2002, 3, 4))):
            im.w(n, size)
            im.do("chmod", mode, "@" + n)
            im.time(n, day)
        im.ed("use", im.at("B.DAT"), "RR", "nm:A.DAT", "PX", "TF", "+", "use", im.at("C.DAT"), "RR", "nm:x.dat", "PX", "TF", "+", "use", im.at("D.DAT"), "RR:01", "PX",
              "+", "record", im.at("D.DAT"), "date=" + stamps((2003, 4, 5)), "+", "sections", im.at("A.DAT"), 2, "+", "sections", im.at("C.DAT"), 2)


def areas(dl):
    im = dl.Image("iso9660-susp-areas-edited", [*dl.XORRISO, "-R"], purpose="continuation areas in places and orders that the documents allow and no writer here uses")
    first = "NM:01" + hexed("n" * 100)
    with im.case("SUSP-011"):
        im.w("name")
        im.ed("use", im.at("name"), "PX", "TF", first, "CE", "NM:01" + hexed("xyz"), "--", f"{FREE}+0", "NM:00" + hexed("n" * 54))
    with im.case("SUSP-012"):
        im.w("name")
        chain = [w for k in range(30) for w in ("--", f"{FREE + 1}+{28 * k}")]
        im.ed("use", im.at("name"), "PX", "TF", first, *chain, "--", f"{FREE + 1}+840", "NM:00" + hexed("tail"))
    with im.case("SUSP-013"):
        im.w("name")
        im.ed("use", im.at("name"), "PX", "TF", first, "--", "1+0", "NM:00" + hexed("tail"))
    with im.case("SUSP-014"):
        im.link("l", "a" * 200)
        im.ed("use", im.at("l"), "PX", "TF", "NM", "--", f"{FREE + 2}+1841", "SL")


def extensions(dl):
    def disc(slug, purpose, *words):
        return dl.Image(slug, ["xorriso", "-no_rc", "-compliance", ":".join(words), "-xattr", "on", "-as", "mkisofs", "-R"], purpose=purpose)

    def file(im, name):
        im.w(name)
        im.do("chmod", "0640", "@" + name)
        im.do("setfattr", "-n", "user.comment", "-v", "hello", "@" + name)
    im = disc("iso9660-susp-two-extensions", "Rock Ridge and AAIP on one disc, each announced and selected by ES, with entries of AAIP between those of Rock Ridge", "rrip_tf_long", "aaip_susp_1_12")
    with im.case("SUSP-004", root=True):
        file(im, "/Long Mixed-Case Name.txt")

    im = disc("iso9660-susp-foreign-first", "an extension that no reader knows, announced before Rock Ridge, whose entries have a Rock Ridge signature", "aaip_susp_1_12")
    with im.case("SUSP-004", root=True):
        file(im, "/zz foreign.txt")
    with im.case("SUSP-020", root=True):
        im.ed("use", "/.", "SP", "ES:01", "PX", "TF", "--", f"{FREE}+0", "ER#2", "ER", "ES:00", "AL", "+", "use", "/..", "ES:01", "PX", "TF",
              "+", "use", "/zz foreign.txt", "ES:01", "PX", "TF", "NM", "ES:00", "NM:00" + hexed("F" * 17),
              "then", "put", "system use entry ER (occurrence 1) of path /.", 8, 9, hexed("TEST_0001"))


def long_times(dl):
    im = dl.Image("iso9660-rock-long-times", ["xorriso", "-no_rc", "-compliance", "rrip_tf_long:always_gmt_off", "-xattr", "on", "-outdev", "stdio:$IMG", "-rockridge", "on", "-map", "$SRC", "/",
                                              "-alter_date", "m", "2200.06.15.210000", "/RRATTR013/a.txt", "--", "-alter_date", "m", "1850.06.15.210000", "/RRATTR013/b.txt", "--", "-alter_date", "m", "2200.06.15.210000", "/SUSP005/a.txt", "--", "-commit"],
                  env={"TZ": "JST-9"}, purpose="time stamps of 17 bytes: years that 7 bytes cannot hold, offsets east and west, a date not specified")
    with im.case("RRATTR-013"):
        im.w("a.txt")
        im.w("b.txt", 800)
    with im.case("SUSP-005"):
        im.w("a.txt")
        im.do("setfattr", "-n", "user.comment", "-v", "hello", "@a.txt")
    with im.case("RRATTR-018"):
        im.w("a.txt")
        im.ed("put", "TF stamps of path " + im.at("a.txt"), 0, 17, "30" * 16 + "00")
    with im.case("RRATTR-022"):
        dl.OK.append(("held-before", "ISO9660-RRATTR-022", "the writer makes the form with one offset, and the edit gives a second file one of the other sign"))
        im.w("east.txt")
        im.w("west.txt", 800)
        im.ed("put", "TF stamps of path " + im.at("west.txt"), 0, 17, hexed("2001061507000000") + "ec")


def pointer(n):
    return n.to_bytes(4, "little").hex() + n.to_bytes(4, "big").hex()


def version_1_12(dl):
    im = dl.Image("iso9660-rock-version-1-12", ["xorriso", "-no_rc", "-compliance", "new_rr", "-hardlinks", "on", "-as", "mkisofs", "-R"],
                  purpose="Rock Ridge 1.12 as xorriso writes it, and that version's sparse files, which no writer makes")
    im.case("SUSP-003", root=True)
    with im.case("RRNAME-007"):
        im.w("sub/a.txt")
    with im.case("RRATTR-002"):
        im.w("a.txt")
        im.do("chmod", "0640", "@a.txt")
        im.do("chown", "1000:100", "@a.txt")
    with im.case("RRATTR-016"):
        im.do("mknod", "@wide", "c", "4", "300")
    empty = pointer(0x80000000)

    def sparse(name, size, high, low, depth, *tables):
        sf = "SF:" + pointer(high) + pointer(low) + f"{depth:02x}"
        im.ops("data", name, size, "0=" + (b"SF\x15\1".hex() + sf[3:]), *tables)
        im.ed("use", im.at(name), "PX", "NM", sf)

    def table(block, entries):
        words, at = [], 0
        for k in sorted(entries):
            words += [f"{2048 * block + 8 * at}={empty}*{k - at}"] if k > at else []
            words.append(f"{2048 * block + 8 * k}={pointer(entries[k])}")
            at = k + 1
        return words + ([f"{2048 * block + 8 * at}={empty}*{256 - at}"] if at < 256 else [])
    with im.case("RRATTR-015"):
        sparse("sparse.bin", 4608, 0, 1024, 1, *table(1, {0: 16, 3: 17}), "4096=41*256", "4352=42*256")
    with im.case("RRATTR-023"):
        sparse("sparse2.bin", 72192, 0, 196608, 2, *table(1, {0: 0x40000002, 2: 26}), *table(2, {0: 24, 255: 25}), "6144=41*256", "6400=42*256", "6656=" + hexed("numbers 0123456\n") + "*4096")
        sparse("sparse3.bin", 10496, 1, 256, 4, *table(1, {1: 0x40000002}), *table(2, {0: 0x40000003}), *table(3, {0: 0x40000004}), *table(4, {0: 40}), "10240=41*256")


def relocated(dl):
    im = dl.Image("iso9660-rock-relocated", [*dl.XORRISO, "-R", "-rr_reloc_dir", "rr_moved"], purpose="relocated directories in a folder of the user's that was empty and stays listed")
    im.dir("/rr_moved")
    with im.case("RRRELOC-002"):
        p = deep(im)
        im.do("chmod", "0750", "@" + p)
        im.do("chown", "1000:100", "@" + p)
        at, moved = im.at(p), "/rr_moved/d8"
        im.ed("put", "system use entry PX of path " + at, 4, 8, "both32 0x8180", "+", "put", "system use entry PX of path " + at, 20, 8, "both32 1234",
              "+", "put", "recording date and time of path " + at, 0, 7, "46010100000000",
              "+", "put", "system use entry PX of path " + moved, 4, 8, "both32 0x41C0", "+", "put", "system use entry PX of path " + moved, 20, 8, "both32 4321")
    with im.case("RRRELOC-003", root=True, elsewhere="the relocation directory is one for the whole disc"):
        im.w("/RRRELOC003/e2/e3/e4/e5/e6/e7/e8/FILE.TXT")

    im = dl.Image("iso9660-rock-relocated-same", [*dl.XORRISO, "-R", "-rr_reloc_dir", "rr_moved"],
                  purpose="relocated directories of one name, to which xorriso gives one identifier, out of order, and one that holds another")
    with im.case("RRRELOC-006"):
        twins(im)

    im = dl.Image("iso9660-rock-relocated-beside", [*dl.XORRISO, "-R", "-rr_reloc_dir", "rr_moved"], purpose="a relocated directory in a folder rr_moved that has files of the user's")
    with im.case("RRRELOC-004", root=True):
        im.w("/rr_moved/KEEP.TXT")
        im.w("/d1/d2/d3/d4/d5/d6/d7/d8/FILE.TXT", 800)

    im = dl.Image("iso9660-rock-relocated-root", ["xorriso", "-no_rc", "-compliance", "deep_paths_off:rec_mtime_off", "-outdev", "stdio:$IMG", "-rockridge", "on", "-map", "$SRC", "/", "-commit"],
                  purpose="a relocated directory in the root itself, beside the user's files")
    with im.case("RRRELOC-004", root=True):
        im.w("/KEEP.TXT")
        im.w("/d1/d2/d3/d4/d5/d6/d7/d8/FILE.TXT", 800)
    with im.case("RRATTR-010"):
        im.w("a.txt")
        im.time("a.txt", T(2002, 2, 2), T(2003, 3, 3))


def prefixes(dl):
    im = dl.Image("iso9660-rock-xa", [*dl.MKISOFS, "-XA", "-R"], purpose="a CD-ROM XA disc: an XA record before the entries of every directory record")
    with im.case("SUSP-002", root=True):
        im.w("/" + "n" * 200)
        im.w("/sub/Long Mixed-Case Name.txt", 800)
        im.do("chmod", "0640", "@/sub/Long Mixed-Case Name.txt")

    im = dl.Image("iso9660-rock-prefix-no-xa", [*dl.MKISOFS, "-XA", "-R"], purpose="fourteen bytes of no meaning before the entries of every record but the root's own, which the documents leave out")
    with im.case("SUSP-002", root=True):
        im.w("/Long Mixed-Case Name.txt")
        im.do("chmod", "0640", "@/Long Mixed-Case Name.txt")
        im.do("chown", "1000:100", "@/")
        im.do("chmod", "0751", "@/")
        dl.OK.append(("held-before", "ISO9660-SUSP-002", "the writer makes the form of an XA disc, which the edit turns into that of another disc"))
        none = "raw:" + "00" * 14
        im.ed("use", "/.", "SP", "RR", "PX", "TF", "--", "100+0", "ER", "+", "use", "/..", none, "RR", "PX", "TF", "+", "use", "/Long Mixed-Case Name.txt", none, "RR", "NM", "PX", "TF",
              "+", "put", "primary descriptor", 1024, 8, "00" * 8)

    im = dl.Image("iso9660-session-xa", [*dl.MKISOFS, "-R", "-o", "$IMG", "$SRC/one"], start=1000, mount=["sbsector=1000"],
                  purpose="a last session with XA records whose folder names a file of the first session, which has none")
    with im.case("SUSP-019", root=True):
        im.w("/one/Old Long Name.txt")
        im.w("/two/New Long Name.txt", 800)
        im.do("chmod", "0640", "@/one/Old Long Name.txt")
        im.do("chmod", "0600", "@/two/New Long Name.txt")
        im.host("mkisofs", "-quiet", "-XA", "-R", "-M", "$IMG", "-C", "0,1000", "-o", "$OTHER", "$SRC/two")
        im.ed("append", "$OTHER", 1000)

    im = dl.Image("iso9660-session-xa-plain", [*dl.MKISOFS, "-o", "$IMG", "$SRC/one"], start=1000, mount=["sbsector=1000"],
                  purpose="a last session with XA records and Rock Ridge whose folder names a file of the first session, whose record has no system use bytes")
    with im.case("SUSP-019", root=True):
        im.w("/one/Old Long Name.txt")
        im.w("/two/New Long Name.txt", 800)
        im.do("chmod", "0600", "@/two/New Long Name.txt")
        im.host("mkisofs", "-quiet", "-XA", "-R", "-M", "$IMG", "-C", "0,1000", "-o", "$OTHER", "$SRC/two")
        im.ed("append", "$OTHER", 1000)


def makefs(dl):
    im = dl.Image("iso9660-rock-makefs", [*dl.MAKEFS, "-o", "rockridge,archimedes"],
                  purpose="Rock Ridge as makefs writes it: continuation areas across blocks and far from their location, ST before bytes of another system, names without NM")
    im.case("SUSP-003", root=True)
    with im.case("SUSP-007"):
        im.w("subject,fff")
        im.w("zebra second.txt", 800)
        im.do("chmod", "0640", "@zebra second.txt")
    with im.case("SUSP-015"):
        for n in range(1, 21):
            im.link(f"l{n:02}", "a" * 200)
    with im.case("SUSP-016"):
        for n in range(1, 4):
            im.link(f"l{n:02}", "b" * 200)
    with im.case("SUSP-018"):
        im.w("n" * 200 + ",fff")
    with im.case("RRNAME-002"):
        im.w("DOCS/readme.txt")
    with im.case("RRLINK-007"):
        im.w("target.txt")
        im.link("link", "target.txt")


def bsdtar(dl):
    im = dl.Image("iso9660-rock-bsdtar", ["bsdtar", "-cf", "$IMG", "--format=iso9660", "--options", "!joliet", "@$SRC/in.tar"],
                  purpose="Rock Ridge as libarchive writes it: a name longer than a program's 255 bytes, and only the times that are known")
    im.case("RRNAME-009", root=True)
    im.case("RRATTR-011", root=True)
    im.ops("pax", "/in.tar", "RRNAME009/" + "a" * 256 + "=mtime:992606400", "RRATTR011/m.txt=mtime:1012651200", f"RRATTR011/b.txt=mtime:1012651200,LIBARCHIVE.creationtime:{T(2001, 1, 1)}")
