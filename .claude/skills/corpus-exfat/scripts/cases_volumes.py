"""Valid forms made by the format command and the driver, and edits of volumes of their own."""
import records


def images(m):
    dl = m.dl
    recs = records.load()
    shows = lambda c: m.shows(recs[c])  # noqa: E731
    four = ["mkfs.exfat", "-c", "4096"]

    # ---- the volume of plain use: every form of a file or folder that the driver writes, in a folder each
    im = dl.Image("exfat-val-driver-files", [*four, "-i", "0x89ABCDEF", "-L", "CORPUS"], purpose="a volume in use: files, folders, names, times and allocations as the driver writes them")
    o = lambda c, *a, **k: im.case(c, shows(c), *a, **k)  # noqa: E731
    im.vm("mkdir", "$MOUNT/reuse")
    here = ["EXFAT-VAL-ENTRY-001", "EXFAT-VAL-BITMAP-001", "EXFAT-VAL-CHAIN-001", "EXFAT-VAL-CHAIN-003", "EXFAT-VAL-CHAIN-007", "EXFAT-VAL-DIR-001", "EXFAT-VAL-DIR-002", "EXFAT-VAL-DIR-003", "EXFAT-VAL-DIR-004", "EXFAT-VAL-DIR-005", "EXFAT-VAL-DIR-006", "EXFAT-VAL-FILE-001", "EXFAT-VAL-FILE-002", "EXFAT-VAL-FILE-004",
            "EXFAT-VAL-NAME-002", "EXFAT-VAL-NAME-004", "EXFAT-VAL-NAME-006", "EXFAT-VAL-NAME-007", "EXFAT-VAL-NAME-009", "EXFAT-VAL-ENTRY-002", "EXFAT-VAL-ENTRY-003", "EXFAT-VAL-TIME-002", "EXFAT-VAL-TIME-005", "EXFAT-VAL-UPCASE-001"]
    for c in here:
        o(c)
    o("EXFAT-VAL-CHAIN-003", forms=["entry.type=file & stream.nofat & alloc.clusters>1 & alloc.fat=stale", "entry.type=file & stream.nofat & alloc.clusters>1 & alloc.fat=zero"])
    o("EXFAT-VAL-ENTRY-001", forms=["entry.type=dir & entry.attr=17", "entry.type=dir & entry.attr=51"])
    o("EXFAT-VAL-NAME-004", forms=["name.cased_wide", "name.wide", "!name.nonascii & name.lower"])
    im.cases["EXFAT-VAL-CHAIN-003"].shows = "Follows the FAT although the flag says that it does not count: an error for zero, whose entries are 0, and for subject, whose entries are the links of a deleted file, every second cluster and then the end, so the file is cut or has bytes of others."
    im.cases["EXFAT-VAL-CHAIN-007"].shows = "Keeps using one FAT sector, or indexes the sector wrongly, and returns wrong content or an error from the link on that lies in the next FAT sector."
    # clusters that held something, for the files that must show old bytes or old links: freed before the volume is opened anew
    im.w("/reuse/old", 16 * 4096)
    im.pieces(3, 4096, "/reuse/x", "/reuse/y")
    im.w("/reuse/end", 100)
    im.vm("sync")
    im.vm("rm", "$MOUNT/reuse/old", "$MOUNT/reuse/x", "$MOUNT/reuse/y")
    im.reopen()
    with o("EXFAT-VAL-FILE-001"):
        im.w("subject", 1000)
        im.vm("sync")
        im.vm("truncate", "-s", "600", "@/subject")
        im.vm("sync")
        im.vm("truncate", "-s", "12288", "@/subject")
    with o("EXFAT-VAL-FILE-002"):
        im.vm("fallocate", "-l", "10000", "@/subject")
    im.w("/reuse/between", 10 * 4096)
    with o("EXFAT-VAL-CHAIN-003"):
        im.w("subject", 20000)
        im.w("pad", 4096)                                      # the last cluster with an old link: `zero` gets those behind /reuse/end
        im.w("zero", 10000)
    with o("EXFAT-VAL-CHAIN-001"):
        im.pieces(3, 4096, "a", "b")
    with o("EXFAT-VAL-DIR-001"):
        im.vm("mkdir", "@/d")
        im.names("d", 1, 40, "f%02d")
        im.names("d", 1, 2, "sixteen-chars-%02d")
        im.vm("mkdir", "@/e")
        im.names("e", 1, 3, "g%d")
    with o("EXFAT-VAL-DIR-002"):
        im.vm("mkdir", "@/d", "@/e")
        im.w("d/first.txt", 0)
    with o("EXFAT-VAL-DIR-004"):
        im.vm("mkdir", "@/d")
        for first, last, more in ((1, 42, "x"), (43, 85, "y"), (86, 87, None)):
            im.names("d", first, last, "f%02d")
            if more:
                im.w(more, 1)
    with o("EXFAT-VAL-DIR-005"):
        im.vm("mkdir", "@/d")
        im.names("d", 1, 43, "f%02d")
    with o("EXFAT-VAL-DIR-006"):
        deep = "@/" + "/".join(f"dir-level-{n:02d}" for n in range(1, 33))
        im.vm("mkdir", "-p", deep)
        im.w(deep + "/file.txt", 100)
    with o("EXFAT-VAL-ENTRY-001"):
        for n in range(16):
            im.w(f"a{n:02d}", 0)
        im.vm("mkdir", *[f"@/d{n:02d}" for n in range(8)])
        for n in range(16):
            im.vm("$OPS", "attr", f"@/a{n:02d}", hex(n & 7 | (n & 8) << 2))
        for n in range(8):
            im.vm("$OPS", "attr", f"@/d{n:02d}", hex((n & 3) << 1 | (n & 4) << 3))
        im.vm("mkdir", "@/readonly", "@/all")
        im.vm("$OPS", "attr", "@/all", "0x22")
        im.w("readonly/file", 0)
        im.w("all/file", 0)
    with o("EXFAT-VAL-FILE-004"):
        im.w("empty", 0)
    with o("EXFAT-VAL-NAME-002"):
        im.w("fourteen-chars\U0001F600.txt", 100)
    with o("EXFAT-VAL-NAME-004"):
        for n in ("ReadMe.TXT", "\u00c4rger-\u03a9mega.txt", "\u4e2d\u6587.txt"):
            im.w(n, 100)
    with o("EXFAT-VAL-NAME-006"):
        im.w("aaba.txt", 100)
        im.w("aeaa.txt", 100)
    with o("EXFAT-VAL-NAME-007"):
        for n in ("abcdefghijklmnopqrstuvwxyz0123456789ABCDEFGHI", "abcdefghijklmnopqrstuvwxyz0123", "abcdefghijklmno"):
            im.w(n, 100 + len(n))
    with o("EXFAT-VAL-NAME-009"):
        im.w("a\x7fb.txt", 100)
        im.w("plain.txt", 100)
    with o("EXFAT-VAL-ENTRY-002"):
        im.w("hello.txt", 100)
    with o("EXFAT-VAL-ENTRY-003"):
        for n in ("gone.txt", "keep1.txt", records.LONG, "keep2.txt"):
            im.w(n, 100)
            im.vm("sync")
        im.vm("rm", "@/gone.txt", "@/" + records.LONG)
    with o("EXFAT-VAL-TIME-002"):
        for n, t in (("y2038", "2038-01-19 03:14:08"), ("y2070", "2070-06-15 12:00:00"), ("y2100", "2100-03-01 12:00:00"), ("y2107", "2107-12-31 23:59:58")):
            im.w(n, 100)
            im.vm("touch", "-m", "-a", "-d", t + " UTC", f"@/{n}")
    with o("EXFAT-VAL-TIME-005"):
        im.w("a", 100)
        im.vm("mkdir", "@/d")
        im.vm("touch", "-d", "2024-06-15 12:00:00 UTC", "@/a", "@/d")
    with o("EXFAT-VAL-UPCASE-001"):
        im.w("\u00e9.txt", 100)
        im.w("\uff41.txt", 100)
    with o("EXFAT-VAL-BITMAP-001"):
        im.w("big.bin", 1 << 20)
        for a, b in (("a.bin", "b.bin"), ("c.bin", "d.bin")):
            im.w(a, ranges="0:8192")
            im.w(b, 4096)
            im.w(a, ranges="8192:8192")
        im.vm("sync")
        im.vm("rm", "@/a.bin")
    with o("EXFAT-VAL-CHAIN-007"):                                       # more links than a FAT sector has
        im.pieces(66, 4096, "a", "b")
    im.vm("umount", "$MOUNT")
    im.vm("mount", "-t", "exfat", "-o", "iocharset=utf8,zero_size_dir", "$DEV", "$MOUNT")
    with o("EXFAT-VAL-DIR-003"):
        im.vm("mkdir", "@/d")
    with o("EXFAT-VAL-ENTRY-001"):
        for n in ("readonly", "all"):
            im.host("exfatattrib", "-r", "-d", "$IMG", f"/cases/EXFAT-ATTR-001/{n}")
    for c in ("EXFAT-VAL-BOOT-006", "EXFAT-VAL-BOOT-007", "EXFAT-VAL-BOOT-009", "EXFAT-VAL-BOOT-020"):
        o(c, root=True)

    # ---- the sector size that disks have besides 512; 1024 and 2048 show the same mistake
    for s in (4096,):
        im = dl.Image("exfat-val-boot-001", ["mkfs.exfat", "-s", str(s), "-c", "4096", "-L", "SECTOR"], "64M", plain=True, purpose=f"sectors of {s} bytes")
        records.sector(im)
        im.case("EXFAT-VAL-BOOT-001", shows("EXFAT-VAL-BOOT-001"), root=True)

    # ---- system entries that the driver takes otherwise
    def states(im):
        im.w("/big.bin", 1 << 20)
        for a, b in (("a.bin", "b.bin"), ("c.bin", "d.bin")):
            im.w("/" + a, ranges="0:8192")
            im.w("/" + b, 4096)
            im.w("/" + a, ranges="8192:8192")

    def edited(slug, cid, k, fmt, size, fill, purpose, plain=True):
        im = dl.Image(slug, fmt, size, plain=plain, purpose=purpose)
        fill(im)
        r = recs[cid]
        with im.case(cid, shows(cid), root=True):
            im.ed(*records.edits(cid, records.routes(r)[k]))

    plain = [*four, "-L", "CORPUS"]
    edited("exfat-val-bitmap-006", "EXFAT-VAL-BITMAP-006", 0, plain, "16M", states, "the bitmap entry's reserved flag and bytes are not zero: the driver finds no bitmap and refuses a valid volume")
    edited("exfat-val-bitmap-002", "EXFAT-VAL-BITMAP-002", 0, plain, "16M", states, "the bitmap is longer than the volume needs, the rest of it set")

    def names(*more):
        def fill(im):
            im.abc()
            for n in more:
                im.w("/" + n, 100)
        return fill
    twenty = "abcdefghij0123456789"
    edited("exfat-val-name-008", "EXFAT-VAL-NAME-008", 0, ["mkfs.exfat", "-L", "CORPUS"], "64M", names(twenty), "a name that ends by NameLength alone: the driver shows what lies behind it")
    edited("exfat-val-upcase-004", "EXFAT-VAL-UPCASE-004", 0, ["mkfs.exfat", "-L", "UPC", "--upcase=$UPCASE/scattered.bin"], "64M", names("\u00a2.txt", "\uff41.txt"), "the up-case table's chain is not contiguous")
    for c, table, name, what in (("EXFAT-VAL-UPCASE-002", "literal", "\u00e9.txt", "a table without runs"), ("EXFAT-VAL-UPCASE-005", "run-of-none", "\u00e9.txt", "a run of no characters"),
                                 ("EXFAT-VAL-UPCASE-006", "run-first", "\u00e9.txt", "the table begins with a run"), ("EXFAT-VAL-UPCASE-007", "run-over-sectors", "\u00e9.txt", "a run whose count lies in the next sector")):
        im = dl.Image(c.lower(), ["mkfs.exfat", "-L", "UPC", f"--upcase=$UPCASE/{table}.bin"], "64M", plain=True, purpose="the up-case table: " + what)
        names(name, *(["\uff41.txt"] if c == "EXFAT-VAL-UPCASE-002" else []))(im)
        im.case(c, shows(c), root=True)
