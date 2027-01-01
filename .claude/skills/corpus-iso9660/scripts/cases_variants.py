"""Valid images that hold a variant of a case beside the case's first image, each on a disc of its own: the variant would change what the other cases of that image show."""
SHOWS = {
    "ISO9660-VAL-JOLIET-004": "Takes the leading FE FF of the Joliet name FEFF 0062 006F 006D 002E 0074 0078 0074 as a byte order mark and drops the first character: lists 'bom.txt' instead of '\ufeffbom.txt'; or reads little-endian or Latin-1 and garbles \u0436.txt (0436).",
    "ISO9660-VAL-FILE-004": "Keys files or content by extent location: gives B.DAT the 3000 bytes of A.DAT (the first name's size), lists it as a hard link of A.DAT, or leaves it out or empty; B.DAT's own record says 1000 bytes, the first 1000 of the shared extent.",
    "ISO9660-VAL-RRATTR-003": "Reports default mode and owner for the root (0755, uid 0), which no parent describes, instead of the 0751 of its '.' record. Linux and NetBSD take '.', libarchive and libisofs the record in the parent; for the root there is only '.'.",
    "ISO9660-VAL-RRNAME-003": "Returns only the first or last part; or decodes each NM piece to text before joining them, which breaks the character cut between two entries (replacement characters or a conversion error). The two names are 100 U+0436 and 'x' with 99 U+0436 (200 and 199 bytes): whatever the length of the first piece, one of them is cut inside a character.",
}
UTF8 = ["-input-charset", "utf-8"]


def images(dl):
    case = lambda im, cid: im.case(cid, SHOWS[cid])  # noqa: E731
    im = dl.Image("iso9660-val-joliet-bom", [*dl.XORRISO, "--norock", "-J", *UTF8], purpose="a Joliet disc without Rock Ridge with a name that begins with U+FEFF, which the writer keeps")
    with case(im, "ISO9660-VAL-JOLIET-004"):
        im.many("\ufeffbom.txt", "\u0436.txt", size=60)

    im = dl.Image("iso9660-val-plain-shorter", dl.MKISOFS, purpose="a plain disc on which two records of different names identify one extent, and the second states a shorter data length")
    with case(im, "ISO9660-VAL-FILE-004"):
        im.w("A.DAT", 3000)
        im.do("ln", "@A.DAT", "@B.DAT")
        im.ed("record", im.at("B.DAT"), "size=1000")

    im = dl.Image("iso9660-val-rock-names-cut", [*dl.XORRISO, "-J", "-joliet-long", "-iso-level", "4", *UTF8],
                  purpose="a Rock Ridge and Joliet disc whose long Cyrillic names are cut by the writer between two NM pieces, one of them inside a character, and whose root has a mode of its own (0751)")
    with case(im, "ISO9660-VAL-RRATTR-003"):
        im.do("chmod", "0751", "@/")
        im.dir("dir1")
        im.do("chmod", "0750", "@dir1")
        im.do("chown", "1000:0", "@dir1")
    with case(im, "ISO9660-VAL-RRNAME-003"):
        im.many("\u0436" * 100, "x" + "\u0436" * 99, size=700)
