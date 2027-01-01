"""Discs of more than one session, sound and broken. A later session is a file of its own that the writer makes from the image before it (`$OTHER`); the editor puts it at its
sector. Linux on an image file knows no sessions: the design's mount option says where the last one begins."""

SECOND = 1000                                                  # the sector of a second session, above the first one's end


def images(dl):
    im = dl.Image("iso9660-val-session-appended", [*dl.XORRISO, "-o", "$IMG", "$SRC/one"], start=SECOND, mount=[f"sbsector={SECOND}"],
                  purpose="two sessions, the second appended without a change to the first: its descriptors are at its own start alone")
    with im.case("ISO9660-VAL-SESSION-001", root=True):
        appended(im)
    im.case("ISO9660-VAL-SESSION-004", root=True)

    im = dl.Image("iso9660-val-session-002", *EMULATED, purpose="two sessions on a rewritable disc: sector 16 holds a copy of the newest descriptors")
    with im.case("ISO9660-VAL-SESSION-002", root=True):
        rewritten(im)

    im = dl.Image("iso9660-val-session-003", [*dl.MKISOFS, "-R", "-o", "$IMG", "$SRC/one"], start=2000, mount=["sbsector=2000"],
                  purpose="three sessions, each changing one file and adding one")
    with im.case("ISO9660-VAL-SESSION-003", root=True):
        for n, (k, size) in enumerate((("one", 1000), ("two", 2000), ("three", 3000)), 1):
            im.w(f"/{k}/chg.txt", size)
            im.w(f"/{k}/{k}.txt", 100 * n)
        later(im, "two", SECOND, 0, "-R")
        later(im, "three", 2000, SECOND, "-R")

    im = dl.Image("iso9660-val-session-boot-both", [*dl.XORRISO, "-J", "-b", "boot1.img", "-c", "boot.cat", "-no-emul-boot", "-boot-load-size", "4", "-o", "$IMG", "$SRC/one"],
                  start=SECOND, mount=[f"sbsector={SECOND}"], purpose="two sessions that both can boot, the last without the Joliet tree of the first")
    with im.case("ISO9660-VAL-SESSION-006", root=True):
        im.w("/one/boot1.img", 2048)
        im.w("/two/boot2.img", 4096)
    with im.case("ISO9660-VAL-SESSION-005", root=True):
        im.w("/one/Long First Name.txt", 1000)
        im.w("/two/Second File.txt", 2000)
    with im.case("ISO9660-VAL-SESSION-006", root=True):
        im.host("xorriso", "-no_rc", "-as", "mkisofs", "-M", "$IMG", "-C", f"0,{SECOND}", "-b", "boot2.img", "-c", "boot2.cat", "-no-emul-boot", "-boot-load-size", "8", "-o", "$OTHER", "$SRC/two")
        im.ed("append", "$OTHER", SECOND)

    im = dl.Image("iso9660-val-session-007", [*dl.MKISOFS, "-R", "-C", f"0,{SECOND}", "-o", "$IMG", "$SRC"], start=SECOND, mount=[f"sbsector={SECOND}"],
                  purpose="the last session holds a whole volume, and the first no file system")
    im.w("/a.txt", 3000)
    with im.case("ISO9660-VAL-SESSION-007", root=True):
        im.host("mkisofs", "-quiet", "-R", "-C", f"0,{SECOND}", "-o", "$OTHER", "$SRC")
        im.ed("fill", "0", "00", SECOND * 2048, "+", "append", "$OTHER", SECOND)

    im = dl.Image("iso9660-dmg-session-008", [*dl.XORRISO, "-o", "$IMG", "$SRC/one"], also=["ISO9660-VAL-SESSION-001", "ISO9660-VAL-VD-012", "ISO9660-VAL-VD-013"], start=SECOND, mount=[f"sbsector={SECOND}"],
                  purpose="the last session's primary descriptor is missing: broken")
    appended(im)
    dl.OK.append(("held-before", "ISO9660-DMG-SESSION-008", "the tally looks before the first host step, which appends the session that the edit then damages"))
    with im.case("ISO9660-DMG-SESSION-008", root=True):
        im.ed("fill", SECOND + 16, "00", 2048)

    im = dl.Image("iso9660-grd-session-009", *EMULATED, also=["ISO9660-VAL-SESSION-002"], tool_limit=15, purpose="the size of the first session's volume is 0, so that a walk over the sessions does not move: broken")
    rewritten(im)
    im.accepted.append(("reader word of ISO9660-GRD-SESSION-009: reads-as-valid", "Linux does not step through the sessions"))
    with im.case("ISO9660-GRD-SESSION-009", root=True):
        im.ed("put", "sector 48", 80, 8, "both32 0")


EMULATED = (["xorriso", "-no_rc", "-outdev", "stdio:$IMG", "-map", "$SRC/one", "/", "-commit"],)


def later(im, tree, start, before, *options):
    im.host("mkisofs", "-quiet", *options, "-M", "$IMG", "-C", f"{before},{start}", "-o", "$OTHER", f"$SRC/{tree}")
    im.ed("append", "$OTHER", start)


def appended(im):
    im.w("/one/keep.txt", 5000)
    im.w("/one/same.txt", 3000)
    im.w("/one/gone.txt", 100)
    im.w("/one/dir/f1.txt", 100)
    im.w("/two/same.txt", 4000)
    im.w("/two/new.txt", 200)
    im.w("/two/" + "x" * 200, 300)
    im.host("xorriso", "-no_rc", "-indev", "stdio:$IMG", "-outdev", "stdio:$OTHER", "-grow_blindly", SECOND, "-rm", "/gone.txt", "/dir/f1.txt", "--",
            *(x for n in ("same.txt", "new.txt", "x" * 200) for x in ("-map", "$SRC/two/" + n, "/" + n)), "-commit")
    im.ed("append", "$OTHER", SECOND)


def rewritten(im):
    im.w("/one/keep.txt", 5000)
    im.w("/one/same.txt", 3000)
    im.w("/one/gone.txt", 100)
    im.w("/two/same.txt", 4000)
    im.w("/two/new.txt", 200)
    im.host("xorriso", "-no_rc", "-dev", "stdio:$IMG", "-rm", "/gone.txt", "--", "-map", "$SRC/two/same.txt", "/same.txt", "-map", "$SRC/two/new.txt", "/new.txt", "-commit")
