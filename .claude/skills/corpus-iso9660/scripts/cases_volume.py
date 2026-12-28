"""Valid discs whose form is a state of the volume: the descriptors, blocks of 512 bytes, files past 2 and 4 GiB, El Torito's catalogs."""

NOEMU = ["-no-emul-boot", "-boot-load-size", "4"]
PLAIN = ["--norock"]
OTHER_BOOT = "00434430303101" + b"ACME BOOT SYSTEM".ljust(64, b"\0").hex()   # a boot record of another system: type, CD001, version, its two identifiers


def images(dl):
    partitions(dl)
    identifiers(dl)
    sequences(dl)
    huge(dl)
    small_blocks(dl)
    boot_one(dl)
    boot_many(dl)
    boot_edited(dl)


def partitions(dl):
    im = dl.Image("iso9660-volume-partitions", [*dl.XORRISO, *PLAIN, "-partition_offset", "16"],
                  purpose="a disc for a USB stick: a partition table in the system area, and a second descriptor set and tree at the start of its partition")
    with im.case("VD-002", root=True, shows="Follows the partition table and takes the tree of the partition's own descriptors, whose addresses are 16 blocks less, from the start of the disc: B.DAT then has bytes of A.DAT, "
                                            "which lies before it. Or refuses the disc for its first sectors not being zero."):
        im.w("/A.DAT", 60000)
        im.w("/B.DAT", 5000)
        im.w("/SUB/C.DAT", 700)
        dl.OK.append(("held-before", "ISO9660-VD-002", "the writer makes the form; the edit only puts something where a careless reader looks"))
        im.ed("copy", 38, 2, 22)                               # where the partition's root and SUB lead when they are counted from the disc's start: unused sectors behind its own set

    # with -partition_offset the writer counts an appended partition into the volume, so this is a disc of its own
    im = dl.Image("iso9660-volume-appended", [*dl.XORRISO, *PLAIN, "-append_partition", "2", "0xef", "$SRC/efi.img", "-b", "boot.bin", "-c", "boot.cat", *NOEMU,
                                              "-eltorito-alt-boot", "-e", "--interval:appended_partition_2:all::", "-no-emul-boot", "-o", "$IMG", "$SRC/tree"],
                  purpose="a boot disc with an EFI partition behind the volume, which a boot entry names")
    im.w("/tree/boot.bin", 2048)
    im.w("/efi.img", 65536)
    with im.case("VD-009", root=True):
        im.w("/tree/A.DAT", 5000)
    im.case("ELTORITO-024", root=True)


def identifiers(dl):
    im = dl.Image("iso9660-volume-full-ids", [*dl.MKISOFS, "-V", "V" * 32, "-volset", "S" * 128, "-publisher", "P" * 128, "-p", "", "-A", "", "-sysid", "SYS1",
                                              "-copyright", "C" * 33 + ".TXT", "-abstract", "A" * 33 + ".TXT", "-biblio", "B" * 33 + ".TXT"],
                  purpose="a primary descriptor whose identifiers fill their fields or are blank, a value in a reserved byte, and two terminators with bytes behind their version")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    im.case("VD-006", root=True)
    with im.case("VD-011", root=True):
        im.ed("put", "primary descriptor", 882, 1, "20")
    with im.case("VD-016", root=True):
        im.ed("put", "volume descriptor set terminator", 7, 16, "a5" * 16, "+", "put", "volume descriptor set terminator", 2047, 1, "a5")
    with im.case("VD-012", root=True):
        im.ed("copy", 17, 1, 18)

    im = dl.Image("iso9660-volume-dates", [*dl.MKISOFS, "-V", "My disc \u00e9", "-creation-date", "2001-06-15 12:00:00.00+0530", "-modification-date", "2001-06-16 13:00:00.00-0800"],
                  purpose="a label with lower case, spaces and a character above 7F; volume dates with zones east and west; and two dates of zero bytes")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    im.case("VD-007", root=True)
    im.case("VD-014", root=True)
    with im.case("VD-015", root=True):
        im.ed("put", "primary descriptor", 847, 17, "00 fill", "+", "put", "primary descriptor", 864, 17, "00 fill")


def sequences(dl):
    im = dl.Image("iso9660-volume-two-primaries", dl.MKISOFS, purpose="the primary descriptor recorded twice, with none of its dates specified")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    with im.case("VD-008", root=True):
        im.ed(*" + ".join(f"put|primary descriptor|{o}|17|{'30' * 16}00" for o in (813, 830, 847, 864)).replace(" + ", "|+|").split("|"))
    with im.case("VD-005", root=True):
        im.ed("copy", 17, 1, 18, "+", "copy", 16, 1, 17)

    im = dl.Image("iso9660-volume-boot-record-first", dl.MKISOFS, purpose="a boot record of another system at sector 16, and the primary descriptor behind it")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    with im.case("VD-003", root=True, shows="Takes sector 16 for the primary descriptor: refuses the disc for its type, or reads the root record at offset 156 of the boot record, where another system's bytes are the record "
                                            "of the folder SUB: the root then lists A.TXT alone."):
        im.ed("copy", 17, 1, 18, "+", "copy", 16, 1, 17, "+", "put", "sector 16", 0, 71, OTHER_BOOT, "+", "put", "sector 16", 71, 85, "00 fill", "+",
              "put", "sector 16", 80, 8, "copy: the 8 bytes at offset 80 of the primary descriptor", "+", "put", "sector 16", 120, 20, "copy: the 20 bytes at offset 120 of the primary descriptor", "+",
              "put", "sector 16", 156, 34, "copy: the 34 bytes of the directory record of path /SUB", "+", "put", "sector 16", 188, 2, "0100", "+", "put", "sector 16", 190, 1858, "00 fill")

    # mkisofs makes the disc as the session at sector 64, which leaves room for descriptors; then its set goes to sector 16
    im = dl.Image("iso9660-volume-many-descriptors", [*dl.MKISOFS, "-C", "0,64", "-b", "boot.bin", "-c", "boot.cat", *NOEMU],
                  purpose="nine descriptors: the primary one, six boot records of other systems, a partition descriptor and the terminator")
    im.w("/boot.bin", 2048)
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    with im.case("VD-013", root=True):
        im.ed("append", "$IMG", 64, "+", "fill", 18, "00", 46 * 2048)
    with im.case("ELTORITO-002", root=True):
        im.ed("put", "sector 17", 7, 32, OTHER_BOOT[14:78])
    with im.case("VD-013", root=True):
        im.ed("copy", 17, 1, 18, "+", "copy", 17, 1, 19, "+", "copy", 17, 1, 20, "+", "copy", 17, 1, 21, "+", "copy", 17, 1, 22, "+", "copy", 82, 1, 24, "+", "fill", 80, "00", 3 * 2048)
    with im.case("VD-004", root=True, shows="Adds the partition's location to the addresses of the tree: the root is then read inside the partition, where a copy of the folder SUB lies, and lists A.TXT alone. "
                                            "Or refuses the volume for a descriptor of type 3."):
        im.ed("put", "sector 23", 0, 8, "0343443030310100", "+", "put", "sector 23", 8, 32, "20" * 32, "+", "put", "sector 23", 40, 32, b"CORPUSPART".ljust(32).hex(), "+",
              "put", "sector 23", 72, 8, "both32 80", "+", "put", "sector 23", 80, 8, "both32 90", "+", "put", "sector 23", 88, 1960, "00 fill", "+", "copy", 89, 1, 168)

    im = dl.Image("iso9660-volume-udf-bridge", [*dl.MKISOFS, "-udf", "-R"], purpose="the ISO 9660 half of a disc that is a UDF one too, whose recognition sequence follows the terminator")
    with im.case("VD-017", root=True):
        im.w("/a_long_file_name_of_the_iso9660_half.txt", 700)
        im.w("/SUB/A.TXT", 900)


def huge(dl):
    """The writer gets small files of these names, as it writes every hole out; the editor puts the large ones behind them, by their data alone."""
    im = dl.Image("iso9660-files-huge", [*dl.XORRISO, *PLAIN, "-iso-level", "3", "-o", "$IMG", "$SRC/tree"],
                  purpose="files at and above 2 and 4 GiB, holes in the image but for their marks, and a small one behind them")
    at = 1000

    def large(cid, size, ranges):
        nonlocal at
        name, first = "/" + dl.folder(cid) + "/BIG.DAT", at
        im.w("/tree" + name, 2048)
        im.w("/large" + name, ranges=ranges)
        im.ed("place", "$SRC/large" + name, at)
        at += -(-size // 2048)
        return name, first
    with im.case("FILE-007", root=True):                       # its middle lies 4 GiB below the file of VD-010
        name, first = large("FILE-007", 2 ** 32 - 1, "0:4096,2147483648:4096,4294963200:4095")
        im.ed("record", name, f"ext={first}", f"size={2 ** 32 - 1}")
    with im.case("FILE-006", root=True):
        name, first = large("FILE-006", 2 ** 31, "0:4096,2147479552:4096")
        im.ed("record", name, f"ext={first}", f"size={2 ** 31}")
    with im.case("FILE-008", root=True):
        im.w("/tree/FILE008/BIG.END", 2048)
        name, first = large("FILE-008", 2 ** 32, "0:4096,4294963200:4096")
        im.ed("record", name, f"ext={first}", f"size={2 ** 32 - 2048}", "+", "record", "/FILE008/BIG.END", f"ext={first + 2 ** 21 - 1}", "+", "sections", name, 2)
    with im.case("VD-010", root=True, shows="Counts the byte offset in 32 bits and reads 4 GiB below: Z.TXT then has bytes of FILE007/BIG.DAT."):
        im.w("/tree/VD010/Z.TXT", 700)
        im.ed("place", "$SRC/tree/VD010/Z.TXT", at, "+", "record", "/VD010/Z.TXT", f"ext={at}", "+", "put", "primary descriptor", 80, 8, f"both32 {at + 1}")


def small_blocks(dl):
    im = dl.Image("iso9660-blocks-512", [*dl.XORRISO, *PLAIN, "-iso-level", "3", "-b", "boot.img", "-c", "boot.cat", *NOEMU], mount=["block=512"],
                  purpose="a boot disc with logical blocks of 512 bytes: a file that begins inside a sector, an attribute record of two blocks, an interleaved file, records over the end of a block")
    with im.case("ELTORITO-026", root=True):
        im.w("/boot.img", 2048)
    with im.case("BLOCK-001"):
        im.w("A.DAT", 3000)
        im.ed("blocks", 512)
        im.ed("record", im.at("A.DAT"), "ext=+1", "size=2000")
    with im.case("XAR-002"):
        im.w("A.DAT", 4096)
        im.ed("put", "extent of path " + im.at("A.DAT") + " in the plain tree", 0, 1024, xar(512, 600), "+", "record", im.at("A.DAT"), "xar=2", "size=3000")
    with im.case("INTERLEAVE-005"):
        im.w("A.DAT", 8192)
        im.ed("record", im.at("A.DAT"), "unit=1", "gap=3", "size=1724")
    with im.case("DIR-004"):
        im.many(*[f"F{n:02}.DAT" for n in range(30)], size=100)


def xar(block, use):
    """An extended attribute record: no owner, everything allowed, no date, USE bytes of application use; whole blocks."""
    b = bytearray(250)
    b[8:10] = b"\xaa\xaa"
    for o in (10, 27, 44, 61):
        b[o:o + 17] = b"0" * 16 + b"\0"
    b[180] = 1
    b[246:250] = use.to_bytes(2, "little") + use.to_bytes(2, "big")
    b += b"U" * use
    return bytes(b).ljust(-(-len(b) // block) * block, b"\0").hex()


def boot_one(dl):
    im = dl.Image("iso9660-boot-single", [*dl.XORRISO, *PLAIN, "-b", "boot.bin", "-c", "boot.cat", "-no-emul-boot", "-boot-load-size", "5"],
                  purpose="a boot disc with one entry, whose image ends inside a block")
    im.w("/readme.txt", 700)
    with im.case("ELTORITO-001", root=True):
        im.w("/boot.bin", 4096)
    im.case("ELTORITO-005", root=True)

    im = dl.Image("iso9660-boot-direct-entries", [*dl.XORRISO, *PLAIN, "-b", "boot.bin", "-c", "boot.cat", *NOEMU, "-eltorito-alt-boot", "-e", "efi.img", "-no-emul-boot"],
                  purpose="a boot entry recorded behind the default one without a section header, as older writers did, and a default entry that is not bootable")
    im.w("/boot.bin", 2048)
    im.w("/readme.txt", 700)
    with im.case("ELTORITO-027", root=True):
        im.w("/efi.img", 4096)
        im.ed("put", "boot catalog entry 2", 0, 32, "copy: the 32 bytes of boot catalog entry 3", "+", "put", "boot catalog entry 3", 0, 32, "00 fill")
    with im.case("ELTORITO-003", root=True):
        im.ed("put", "boot catalog default entry", 0, 1, "00")

    im = dl.Image("iso9660-boot-long-catalog", [*dl.MAKEFS, *(x for n in range(1, 71) for x in ("-o", f"bootimage=i386;$SRC/boot/b{n:02}")), "$IMG", "$SRC/tree"],
                  purpose="seventy boot entries, whose catalog takes two sectors and has no header marked as the last")
    im.w("/tree/readme.txt", 700)
    with im.case("ELTORITO-019", root=True):
        for n in range(1, 71):
            im.w(f"/boot/b{n:02}", 2048)
    im.case("ELTORITO-025", root=True)


def boot_many(dl):
    alt = lambda platform, name, *o: ["-eltorito-alt-boot", *(["-eltorito-platform", platform] if platform else []), "-b", name, *o]  # noqa: E731
    im = dl.Image("iso9660-boot-many", [*dl.MKISOFS, "-c", "boot.cat", "-eltorito-platform", "PPC", "-b", "ppc.bin", *NOEMU,
                                        *alt("x86", "seg.bin", *NOEMU, "-boot-load-seg", "0x2000"), *alt("", "off.bin", *NOEMU, "-no-boot"), *alt("", "odd.bin", *NOEMU),
                                        *alt("", "fd12.img"), *alt("", "fd144.img"), *alt("", "fd288.img"), *alt("", "hd.img", "-hard-disk-boot"),
                                        *alt("efi", "efi.img", "-no-emul-boot"), *alt("", "seg.bin", "-no-emul-boot", "-boot-load-size", "8")],
                  purpose="a boot catalog with every kind of entry, in sections of three platforms")
    im.w("/readme.txt", 700)
    with im.case("ELTORITO-011", root=True):
        im.w("/ppc.bin", 2048)
    with im.case("ELTORITO-010", root=True):
        im.w("/seg.bin", 4096)
    with im.case("ELTORITO-016", root=True):
        im.w("/off.bin", 2048)
    with im.case("ELTORITO-008", root=True):
        for n, size in (("fd12", 1228800), ("fd144", 1474560), ("fd288", 2949120)):
            im.w(f"/{n}.img", ranges=f"0:4096,{size - 4096}:4096")
    with im.case("ELTORITO-009", root=True):
        im.ops("disk", "/hd.img", 1032192, 131, 63, 1953)
    with im.case("ELTORITO-007", root=True):
        im.w("/efi.img", ranges="0:4096,33550336:4096")
    im.case("ELTORITO-014", root=True)
    im.case("ELTORITO-021", root=True)
    with im.case("ELTORITO-004", root=True):
        im.w("/odd.bin", 2048)
        im.ed("put", "boot catalog entry 5", 0, 1, "80")


def boot_edited(dl):
    im = dl.Image("iso9660-boot-catalog-edited", [*dl.XORRISO, *PLAIN, "-J", "-b", "boot.bin", "-c", "boot.cat", *NOEMU, "-hide", "boot.bin", "-hide-joliet", "boot.bin",
                                                  *(x for n in "abc" for x in ("-eltorito-alt-boot", "-e", f"{n}.img", "-no-emul-boot"))],
                  purpose="a boot catalog with driver bits, entry extensions, headers without an entry and data behind the last one; the default image is in no folder, and a second boot record follows")
    im.w("/readme.txt", 700)
    with im.case("ELTORITO-020", root=True):
        im.w("/boot.bin", 2048)
    for n, size in (("a", 2048), ("b", 4096), ("c", 6144)):
        im.w(f"/{n}.img", size)
    with im.case("ELTORITO-017", root=True):
        im.ed("put", "boot catalog entry 3", 1, 1, "40")
    with im.case("ELTORITO-018", root=True):                   # a with two extensions, b; then c under a header of its own
        im.ed("put", "boot catalog entry 2", 0, 4, "90ef0200", "+", "put", "boot catalog entry 3", 1, 1, "60", "+", "put", "boot catalog entry 3", 12, 1, "01", "+",
              "put", "boot catalog entry 4", 0, 32, "4420" + "41" * 30, "+", "put", "boot catalog entry 5", 0, 32, "4400" + "42" * 30, "+",
              "put", "boot catalog entry 6", 0, 32, "copy: the 32 bytes of boot catalog entry 4", "+",
              "put", "boot catalog entry 7", 0, 32, "91ef0100" + "00" * 28, "+", "put", "boot catalog entry 8", 0, 32, "copy: the 32 bytes of boot catalog entry 5")
    with im.case("ELTORITO-022", root=True):                   # an empty header before that one, and an empty one last
        im.ed("put", "boot catalog entry 7", 0, 32, "90ef0000" + "00" * 28, "+", "put", "boot catalog entry 8", 0, 32, "90ef0100" + "00" * 28, "+",
              "put", "boot catalog entry 9", 0, 32, "copy: the 32 bytes of boot catalog entry 8", "+", "put", "boot catalog entry 10", 0, 32, "91ef0000" + "00" * 28)
    with im.case("ELTORITO-015", root=True):
        im.ed("put", "boot catalog entry 11", 0, 32, "copy: the 32 bytes of boot catalog entry 3", "+", "put", "boot catalog entry 11", 2, 2, "le16 0x2000")
    with im.case("ELTORITO-023", root=True):
        im.ed("put", "first supplementary descriptor", 0, 2048, OTHER_BOOT + "00" * 1977)
