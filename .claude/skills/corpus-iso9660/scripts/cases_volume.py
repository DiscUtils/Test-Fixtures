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
    im = dl.Image("iso9660-val-vd-012", [*dl.XORRISO, *PLAIN, "-partition_offset", "16"],
                  purpose="a disc for a USB stick: a partition table in the system area, and a second descriptor set and tree at the start of its partition")
    with im.case("ISO9660-VAL-VD-012", root=True, shows="Follows the partition table and takes the tree of the partition's own descriptors, whose addresses are 16 blocks less, from the start of the disc: B.DAT then has bytes of A.DAT, "
                                            "which lies before it. Or refuses the disc for its first sectors not being zero."):
        im.w("/A.DAT", 60000)
        im.w("/B.DAT", 5000)
        im.w("/SUB/C.DAT", 700)
        dl.OK.append(("held-before", "ISO9660-VAL-VD-012", "the writer makes the form; the edit only puts something where a careless reader looks"))
        im.ed("copy", 38, 2, 22)                               # where the partition's root and SUB lead when they are counted from the disc's start: unused sectors behind its own set

    # with -partition_offset the writer counts an appended partition into the volume, so this is a disc of its own
    im = dl.Image("iso9660-val-volume-appended", [*dl.XORRISO, *PLAIN, "-append_partition", "2", "0xef", "$SRC/efi.img", "-b", "boot.bin", "-c", "boot.cat", *NOEMU,
                                              "-eltorito-alt-boot", "-e", "--interval:appended_partition_2:all::", "-no-emul-boot", "-o", "$IMG", "$SRC/tree"],
                  purpose="a boot disc with an EFI partition behind the volume, which a boot entry names")
    im.w("/tree/boot.bin", 2048)
    im.w("/efi.img", 65536)
    with im.case("ISO9660-VAL-VD-018", root=True):
        im.w("/tree/A.DAT", 5000)
    im.case("ISO9660-VAL-ELTORITO-024", root=True)


def identifiers(dl):
    im = dl.Image("iso9660-val-volume-full-ids", [*dl.MKISOFS, "-V", "V" * 32, "-volset", "S" * 128, "-publisher", "P" * 128, "-p", "", "-A", "", "-sysid", "SYS1",
                                              "-copyright", "C" * 33 + ".TXT", "-abstract", "A" * 33 + ".TXT", "-biblio", "B" * 33 + ".TXT"],
                  purpose="a primary descriptor whose identifiers fill their fields or are blank, a value in a reserved byte, and two terminators with bytes behind their version")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    im.case("ISO9660-VAL-VD-016", root=True)
    im.ed("put", "primary descriptor", 882, 1, "20")          # no case asks for the reserved byte, and the disc holds it
    with im.case("ISO9660-VAL-VD-024", root=True):
        im.ed("put", "volume descriptor set terminator", 7, 16, "a5" * 16, "+", "put", "volume descriptor set terminator", 2047, 1, "a5")
    with im.case("ISO9660-VAL-VD-020", root=True):
        im.ed("copy", 17, 1, 18)

    im = dl.Image("iso9660-val-volume-dates", [*dl.MKISOFS, "-V", "My disc \u00e9", "-creation-date", "2001-06-15 12:00:00.00+0530", "-modification-date", "2001-06-16 13:00:00.00-0800"],
                  purpose="a label with lower case, spaces and a character above 7F; volume dates with zones east and west; and two dates of zero bytes")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    im.case("ISO9660-VAL-VD-017", root=True)
    im.case("ISO9660-VAL-VD-022", root=True)
    with im.case("ISO9660-VAL-VD-023", root=True):
        im.ed("put", "primary descriptor", 847, 17, "00 fill", "+", "put", "primary descriptor", 864, 17, "00 fill")


def sequences(dl):
    im = dl.Image("iso9660-val-vd-015", dl.MKISOFS, purpose="the primary descriptor recorded twice, with none of its dates specified")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    with im.unnamed():
        im.ed(*" + ".join(f"put|primary descriptor|{o}|17|{'30' * 16}00" for o in (813, 830, 847, 864)).replace(" + ", "|+|").split("|"))
    with im.case("ISO9660-VAL-VD-015", root=True):
        im.ed("copy", 17, 1, 18, "+", "copy", 16, 1, 17)

    im = dl.Image("iso9660-val-vd-013", dl.MKISOFS, purpose="a boot record of another system at sector 16, and the primary descriptor behind it")
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    with im.case("ISO9660-VAL-VD-013", root=True, shows="Takes sector 16 for the primary descriptor: refuses the disc for its type, or reads the root record at offset 156 of the boot record, where another system's bytes are the record "
                                            "of the folder SUB: the root then lists A.TXT alone."):
        im.ed("copy", 17, 1, 18, "+", "copy", 16, 1, 17, "+", "put", "sector 16", 0, 71, OTHER_BOOT, "+", "put", "sector 16", 71, 85, "00 fill", "+",
              "put", "sector 16", 80, 8, "copy: the 8 bytes at offset 80 of the primary descriptor", "+", "put", "sector 16", 120, 20, "copy: the 20 bytes at offset 120 of the primary descriptor", "+",
              "put", "sector 16", 156, 34, "copy: the 34 bytes of the directory record of path /SUB", "+", "put", "sector 16", 188, 2, "0100", "+", "put", "sector 16", 190, 1858, "00 fill")

    # mkisofs makes the disc as the session at sector 64, which leaves room for descriptors; then its set goes to sector 16
    im = dl.Image("iso9660-val-volume-many-descriptors", [*dl.MKISOFS, "-C", "0,64", "-b", "boot.bin", "-c", "boot.cat", *NOEMU],
                  purpose="nine descriptors: the primary one, six boot records of other systems, a partition descriptor and the terminator")
    im.w("/boot.bin", 2048)
    im.w("/HELLO.TXT", 700)
    im.w("/SUB/A.TXT", 900)
    with im.case("ISO9660-VAL-VD-021", root=True):
        im.ed("append", "$IMG", 64, "+", "fill", 18, "00", 46 * 2048)
    with im.case("ISO9660-VAL-ELTORITO-002", root=True):
        im.ed("put", "sector 17", 7, 32, OTHER_BOOT[14:78])
    with im.case("ISO9660-VAL-VD-021", root=True):
        im.ed("copy", 17, 1, 18, "+", "copy", 17, 1, 19, "+", "copy", 17, 1, 20, "+", "copy", 17, 1, 21, "+", "copy", 17, 1, 22, "+", "copy", 82, 1, 24, "+", "fill", 80, "00", 3 * 2048)
    with im.case("ISO9660-VAL-VD-014", root=True, shows="Adds the partition's location to the addresses of the tree: the root is then read inside the partition, where a copy of the folder SUB lies, and lists A.TXT alone. "
                                            "Or refuses the volume for a descriptor of type 3."):
        im.ed("put", "sector 23", 0, 8, "0343443030310100", "+", "put", "sector 23", 8, 32, "20" * 32, "+", "put", "sector 23", 40, 32, b"CORPUSPART".ljust(32).hex(), "+",
              "put", "sector 23", 72, 8, "both32 80", "+", "put", "sector 23", 80, 8, "both32 90", "+", "put", "sector 23", 88, 1960, "00 fill", "+", "copy", 89, 1, 168)

    im = dl.Image("iso9660-val-vd-025", [*dl.MKISOFS, "-udf", "-R"], purpose="the ISO 9660 half of a disc that is a UDF one too, whose recognition sequence follows the terminator")
    with im.case("ISO9660-VAL-VD-025", root=True):
        im.w("/a_long_file_name_of_the_iso9660_half.txt", 700)
        im.w("/SUB/A.TXT", 900)


def huge(dl):
    """The writer gets small files of these names, as it writes every hole out; the editor puts the large ones behind them, by their data alone."""
    im = dl.Image("iso9660-val-files-huge", [*dl.XORRISO, *PLAIN, "-iso-level", "3", "-o", "$IMG", "$SRC/tree"],
                  purpose="files at and above 2 and 4 GiB, holes in the image but for their marks, and a small one behind them")
    at = 1000

    def large(cid, size, ranges):
        nonlocal at
        name, first = "/" + dl.tally_folder(cid) + "/BIG.DAT", at
        im.w("/tree" + name, 2048)
        im.w("/large" + name, ranges=ranges)
        im.ed("place", "$SRC/large" + name, at)
        at += -(-size // 2048)
        return name, first
    with im.case("ISO9660-VAL-FILE-007", root=True):                       # its middle lies 4 GiB below the file of ISO9660-VAL-VD-019
        name, first = large("ISO9660-VAL-FILE-007", 2 ** 32 - 1, "0:4096,2147483648:4096,4294963200:4095")
        im.ed("record", name, f"ext={first}", f"size={2 ** 32 - 1}")
    with im.case("ISO9660-VAL-FILE-006", root=True):
        name, first = large("ISO9660-VAL-FILE-006", 2 ** 31, "0:4096,2147479552:4096")
        im.ed("record", name, f"ext={first}", f"size={2 ** 31}")
    with im.case("ISO9660-VAL-FILE-008", root=True):
        im.w("/tree/FILE008/BIG.END", 2048)
        name, first = large("ISO9660-VAL-FILE-008", 2 ** 32, "0:4096,4294963200:4096")
        im.ed("record", name, f"ext={first}", f"size={2 ** 32 - 2048}", "+", "record", "/FILE008/BIG.END", f"ext={first + 2 ** 21 - 1}", "+", "sections", name, 2)
    with im.case("ISO9660-VAL-VD-019", root=True, shows="Counts the byte offset in 32 bits and reads 4 GiB below: Z.TXT then has bytes of FILE007/BIG.DAT."):
        im.w("/tree/VD010/Z.TXT", 700)
        im.ed("place", "$SRC/tree/VD010/Z.TXT", at, "+", "record", "/VD010/Z.TXT", f"ext={at}", "+", "put", "primary descriptor", 80, 8, f"both32 {at + 1}")


def small_blocks(dl):
    im = dl.Image("iso9660-val-blocks-512", [*dl.XORRISO, *PLAIN, "-iso-level", "3", "-b", "boot.img", "-c", "boot.cat", *NOEMU], mount=["block=512"],
                  purpose="a boot disc with logical blocks of 512 bytes: a file that begins inside a sector, an attribute record of two blocks")
    with im.case("ISO9660-VAL-ELTORITO-026", root=True):
        im.w("/boot.img", 2048)
    with im.case("ISO9660-VAL-VD-001"):
        im.w("A.DAT", 3000)
        im.ed("blocks", 512)
        im.ed("record", im.at("A.DAT"), "ext=+1", "size=2000")
    with im.unnamed("XAR002"):
        im.w("A.DAT", 4096)
        im.ed("put", "extent of path " + im.at("A.DAT") + " in the plain tree", 0, 1024, xar(512, 600), "+", "record", im.at("A.DAT"), "xar=2", "size=3000")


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
    im = dl.Image("iso9660-val-boot-single", [*dl.XORRISO, *PLAIN, "-b", "boot.bin", "-c", "boot.cat", "-no-emul-boot", "-boot-load-size", "5"],
                  purpose="a boot disc with one entry, whose image ends inside a block")
    im.w("/readme.txt", 700)
    with im.case("ISO9660-VAL-ELTORITO-001", root=True):
        im.w("/boot.bin", 4096)
    im.case("ISO9660-VAL-ELTORITO-005", root=True)

    im = dl.Image("iso9660-val-eltorito-003", [*dl.XORRISO, *PLAIN, "-b", "boot.bin", "-c", "boot.cat", *NOEMU, "-eltorito-alt-boot", "-e", "efi.img", "-no-emul-boot"],
                  purpose="a default boot entry that is not bootable, before a section with a bootable one")
    im.w("/boot.bin", 2048)
    im.w("/readme.txt", 700)
    with im.case("ISO9660-VAL-ELTORITO-003", root=True):
        im.w("/efi.img", 4096)
        im.ed("put", "boot catalog default entry", 0, 1, "00")

    im = dl.Image("iso9660-val-boot-long-catalog", [*dl.MAKEFS, *(x for n in range(1, 71) for x in ("-o", f"bootimage=i386;$SRC/boot/b{n:02}")), "$IMG", "$SRC/tree"],
                  purpose="seventy boot entries, whose catalog takes two sectors and has no header marked as the last")
    im.w("/tree/readme.txt", 700)
    with im.case("ISO9660-VAL-ELTORITO-019", root=True):
        for n in range(1, 71):
            im.w(f"/boot/b{n:02}", 2048)
    im.case("ISO9660-VAL-ELTORITO-025", root=True)


def boot_many(dl):
    alt = lambda platform, name, *o: ["-eltorito-alt-boot", *(["-eltorito-platform", platform] if platform else []), "-b", name, *o]  # noqa: E731
    im = dl.Image("iso9660-val-boot-many", [*dl.MKISOFS, "-c", "boot.cat", "-eltorito-platform", "PPC", "-b", "ppc.bin", *NOEMU,
                                        *alt("x86", "seg.bin", *NOEMU, "-boot-load-seg", "0x2000"), *alt("", "off.bin", *NOEMU, "-no-boot"), *alt("", "odd.bin", *NOEMU),
                                        *alt("", "fd12.img"), *alt("", "fd144.img"), *alt("", "fd288.img"), *alt("", "hd.img", "-hard-disk-boot"),
                                        *alt("efi", "efi.img", "-no-emul-boot"), *alt("", "seg.bin", "-no-emul-boot", "-boot-load-size", "8")],
                  purpose="a boot catalog with every kind of entry, in sections of three platforms")
    im.w("/readme.txt", 700)
    with im.case("ISO9660-VAL-ELTORITO-011", root=True):
        im.w("/ppc.bin", 2048)
    with im.case("ISO9660-VAL-ELTORITO-010", root=True):
        im.w("/seg.bin", 4096)
    with im.case("ISO9660-VAL-ELTORITO-016", root=True):
        im.w("/off.bin", 2048)
    with im.case("ISO9660-VAL-ELTORITO-008", root=True):
        for n, size in (("fd12", 1228800), ("fd144", 1474560), ("fd288", 2949120)):
            im.w(f"/{n}.img", ranges=f"0:4096,{size - 4096}:4096")
    with im.case("ISO9660-VAL-ELTORITO-009", root=True):
        im.ops("disk", "/hd.img", 1032192, 131, 63, 1953)
    with im.case("ISO9660-VAL-ELTORITO-007", root=True):
        im.w("/efi.img", ranges="0:4096,33550336:4096")
    im.case("ISO9660-VAL-ELTORITO-014", root=True)
    im.case("ISO9660-VAL-ELTORITO-021", root=True)
    with im.case("ISO9660-VAL-ELTORITO-007", root=True):
        im.w("/odd.bin", 2048)


def boot_edited(dl):
    im = dl.Image("iso9660-val-boot-catalog-edited", [*dl.XORRISO, *PLAIN, "-J", "-b", "boot.bin", "-c", "boot.cat", *NOEMU, "-hide", "boot.bin", "-hide-joliet", "boot.bin",
                                                  *(x for n in "abc" for x in ("-eltorito-alt-boot", "-e", f"{n}.img", "-no-emul-boot"))],
                  purpose="a boot disc whose default image is in no folder, and whose descriptors have a second boot record, of another system")
    im.w("/readme.txt", 700)
    with im.case("ISO9660-VAL-ELTORITO-020", root=True):
        im.w("/boot.bin", 2048)
    for n, size in (("a", 2048), ("b", 4096), ("c", 6144)):
        im.w(f"/{n}.img", size)
    with im.case("ISO9660-VAL-ELTORITO-023", root=True):
        im.ed("put", "first supplementary descriptor", 0, 2048, OTHER_BOOT + "00" * 1977)
