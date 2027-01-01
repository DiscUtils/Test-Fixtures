"""Images of valid forms that no program at hand writes: the driver makes the files, field edits the rest. Imported by make-designs.py."""
from cases_files import half
from cases_volumes import simple_files
from designlib import Image


def supers():
    im = Image("btrfs-val-super-edited", ["-b", "200M"], purpose="a volume smaller than its disk whose super block has odd but valid values: unknown compat bits, flags of an error and of a restored dump, a total that is no multiple of a sector, "
               "another device item than the chunk tree; boot code in front of it, and device statistics")
    with im.case("BTRFS-VAL-SUPER-004", "Shows the disk's length as the volume's. Right: 200 MiB less 512 bytes."):
        simple_files(im)
    for c, shows in (("BTRFS-VAL-SUPER-006", "Refuses the volume for a bit that it does not know in compat or compat_ro. Right: neither stops a reader."),
                     ("BTRFS-VAL-SUPER-007", "Expects the flags of a new volume. Right: ERROR and METADUMP_V2 do not stop a reader."),
                     ("BTRFS-VAL-SUPER-010", "Asks for a multiple of the sector size and refuses the volume, or rounds the size. Right: the size as it is stored."),
                     ("BTRFS-VAL-SUPER-011", "Sees 55 AA at byte 510 and takes the disk for a partitioned one without partitions. Right: the volume begins at byte 0.")):
        im.case(c, shows, root=True)
    total = f"u64 {(200 << 20) - 512}"
    with im.case("BTRFS-VAL-SUPER-006", root=True):
        im.ed("super", "compat_ro_flags bit 63@187", "80", "super", "compat_flags@172", "u64 1")
    with im.case("BTRFS-VAL-SUPER-007", root=True):
        im.ed("super", "flags@56", "u64 17179869189")
    with im.case("BTRFS-VAL-SUPER-010", root=True):
        im.ed("super", "total_bytes@112", total, "super copy 1", "total_bytes@112", total, "super copy 1", "dev_item.total_bytes@209", total, "device item 1", "total_bytes@8", total)
    # the super block's copy of the device item differs from the chunk tree's: part of the volume, aimed at by no case
    im.ed("super", "dev_item.total_bytes@209", "u64 1048576", "super", "dev_item.bytes_used@217", "u64 0")
    with im.case("BTRFS-VAL-SUPER-011", root=True):
        im.ed("device 1 byte 0", "jump@0", "eb 63 90", "device 1 byte 0", "boot code@3", "90 x 443", "device 1 byte 0", "partition entries@446", "00 x 64",
              "device 1 byte 0", "signature@510", "55 aa", "device 1 byte 0", "boot loader@512", "a5 x 65024")
    # device statistics that count errors: likewise part of the volume only
    im.ed(*[w for k, n in enumerate(("write_errs", "read_errs", "flush_errs", "corruption_errs", "generation_errs")) for w in ("data of (0, 249, 1) of tree 4", f"{n}@{8 * k}", f"u64 {k + 1}")])


def grown():
    """What the files hold whose size an edit raised: the bytes written, then zeros."""
    c = lambda path, o, n, **more: {"offset": o, "length": n, "kind": "content", "identity": path, **more}  # noqa: E731
    z = lambda o, n: {"offset": o, "length": n, "kind": "zero"}  # noqa: E731
    out = {f"/cases/BTRFS-FILE-003/{n}": [c(f"/cases/BTRFS-FILE-003/{n}", 0, had), z(had, size - had)] for n, had, size in (("i", 4000, 10000), ("s", 100, 10000), ("t", 100, 200))}
    g = "/cases/BTRFS-COMP-007/g"
    return {**out, g: [x for o in range(0, 16384, 4096) for x in (c(g, o, 2048, stream=1), z(o + 2048, 2048))] + [z(16384, 4096)]}


def forms():
    im = Image("btrfs-val-forms-edited", purpose="values that a reader has to take and that today's driver does not write: in names, times, flags, numbers, extents", content=grown())
    now = lambda name: f"path /cases/{im.now.folder}/{name}"  # noqa: E731

    def fields(where, *pairs):
        im.ed(*[w for f, v in pairs for w in (where, f, v)])

    todo = []
    later = lambda f: todo.append((im.now, f))  # noqa: E731            the driver's work comes first, then the edits
    with im.case("BTRFS-VAL-COMPRESS-007", "Fails on the short stream or returns what its buffer held; or makes a buffer of ram_bytes, 1 TiB. Right: `g` with 4096 zeros at its end, `h` of 16 KiB."):
        im.remount("compress-force=zlib")
        half(im, "/g", 16384)
        half(im, "/h", 16384)
        im.sync()
        later(lambda: fields("extent at 0 of " + now("g"), ("ram_bytes@8", "u64 20480"), ("num_bytes@45", "u64 20480")))
        later(lambda: fields("inode of " + now("g"), ("size@16", "u64 20480"), ("nbytes@24", "u64 20480")))
        later(lambda: fields("extent at 0 of " + now("h"), ("ram_bytes@8", "u64 1099511627776")))
    with im.case("BTRFS-VAL-EXTENT-003", "Cuts the file at ram_bytes, or returns what its buffer held behind it. Right: zeros up to 10000 bytes in `s` and in the compressed `i`, up to 200 in `t`.", forms=["ext.inline_short>=1 & inode.size=200", "ext.inline_short>=1 & comp.inline=zlib"]):
        im.w("/i", 4000)
        im.sync()
        im.remount("compress=no")
        im.w("/s", 100)
        im.w("/t", 100)
        for n, size in (("s", 10000), ("t", 200), ("i", 10000)):
            later(lambda n=n, size=size: fields("inode of " + now(n), ("size@16", f"u64 {size}")))
    with im.case("BTRFS-VAL-CSUM-005", "Compares all 32 bytes of the checksum field and refuses the block. Right: the first 4 count.", root=True):
        for b in ("super", "root block of tree 5", "root block of tree 7"):
            later(lambda b=b: im.ed(b, "csum@4", "a5 x 28", "--stale", b))
    with im.case("BTRFS-VAL-DIR-007", "Compares the whole type byte: `file` of no known type, or `dir` not entered. Right: bit 7 aside."):
        im.w("/file", 100)
        im.vm("mkdir", "@/dir")
        im.w("/dir/inner", 100)
        for n, t in (("file", 129), ("dir", 130)):
            for k in ("item", "index"):
                later(lambda n=n, t=t, k=k: fields(f"dir {k} of " + now(n), ("type@29", f"u8 {t}")))
    with im.case("BTRFS-VAL-DIR-012", "Keeps the index in 32 bits, 1 here: `c` comes first or not at all. Right: a, b, c."):
        im.vm("mkdir", "@/d")
        for n in "abc":
            im.w("/d/" + n, 100)
        later(lambda: fields("ref of " + now("d/c"), ("index@0", "u64 4294967298")))
        later(lambda: fields("header of dir index of " + now("d/c"), ("key.offset@9", "u64 4294967298")))
    with im.case("BTRFS-VAL-EXTENT-012", "Expects ram_bytes and disk_num_bytes to be equal. Right: 16 KiB."):
        im.w("/t", 65536)
        im.sync()
        im.vm("truncate", "-s", 16384, "@/t")
        later(lambda: fields("extent at 0 of " + now("t"), ("ram_bytes@8", "u64 16384")))
    with im.case("BTRFS-VAL-INODE-007", "Makes a date that ends with the year 9999 and fails: the file is not listed. Right: the file, whatever its date."):
        im.w("/old", 100)
        later(lambda: fields("inode of " + now("old"), *[(f"{n}.{part}@{o + k}", v) for n, o, sec in (("atime", 112, 1844043255370), ("ctime", 124, 1844516640970), ("mtime", 136, 1844358788170), ("otime", 148, 1844201021770))
                                                         for part, k, v in (("sec", 0, f"u64 {sec}"), ("nsec", 8, "u32 955161600"))]))
    with im.case("BTRFS-VAL-INODE-008", "Makes a date of nanoseconds beyond a second without a look at them and fails. Right: the file."):
        im.w("/f", 100)
        later(lambda: fields("inode of " + now("f"), ("atime.nsec@120", "u32 4294967295"), ("ctime.nsec@132", "u32 1500000000"), ("mtime.nsec@144", "u32 1000000000"), ("otime.nsec@156", "u32 1999999999")))
    with im.case("BTRFS-VAL-INODE-012", "Tests the flags as one word of 64 bits and refuses the file. Right: 100 bytes."):
        im.w("/f", 100)
        later(lambda: fields("inode of " + now("f"), ("flags@64", "u64 8589934592")))
    with im.case("BTRFS-VAL-SYMLINK-004", "Returns the stream as the target. Right: 128 bytes, `target/` over and over."):
        im.vm("ln", "-s", "abcdefgh-symlink01", "@/l")
        later(lambda: fields("extent at 0 of " + now("l"), ("ram_bytes@8", "u64 128"), ("compression@16", "01"), ("inline data@21", "78da2b492c4a4f2dd12f19280a008b7b31a2")))
        later(lambda: fields("inode of " + now("l"), ("size@16", "u64 128"), ("nbytes@24", "u64 128")))
    with im.case("BTRFS-VAL-TREE-009", "Fails on an item type that it does not know, or stops there: the roots behind it are not found. Right: the subvolume `s` with its file."):
        im.vm("btrfs", "subvolume", "create", "@/s")
        im.w("/s/f", 100)
        later(lambda: im.ed("header of (6, 12, 6) of the root tree", "key.type@8", "32"))
    with im.case("BTRFS-VAL-INODE-009", "Keeps 32 bits of the number, or takes it as signed: `b` is shown as another file, `c` not found. Right: three files.", forms=["inode.id=18446744073709551359", "inode.id=4294967553"]):
        for n in "abc":
            im.w("/" + n, 100)
        for n, to in (("c", 18446744073709551359), ("b", 4294967553)):
            later(lambda n=n, to=to: renumber(im, now(n), to))
    im.sync()
    for case, f in todo:
        with case:
            f()


def renumber(im, path, to):
    """Another inode number for a file whose items are the last of the tree. The items are looked up before the first edit of a command, so one command does it."""
    im.ed(*[w for part in ("inode", "ref", "extent at 0") for w in (f"header of {part} of {path}", "key.objectid@0", f"u64 {to}")],
          f"dir item of {path}", "location.objectid@0", f"u64 {to}", f"dir index of {path}", "location.objectid@0", f"u64 {to}")


def number_cache():
    im = Image("btrfs-val-inode-015", size="128M", purpose="the inode number cache of kernels before 5.11: an inode without a name; its link count is wrong for the checker, so it has a volume of its own")
    with im.case("BTRFS-VAL-INODE-015", "Refuses the number, or shows the nameless inode as a file. Right: `here` alone."):
        im.w("/here", 100)
        im.sync()
        im.ed("insert (-12, 1, 0) of tree 5", "u64 0 u64 5 00 x 24 u32 1 00 x 8 u32 33152 00 x 8 u64 24 00 x 88")


supers()
forms()
number_cache()


def folder_size_zero():
    """An image of its own, as btrfs check reports the volume."""
    im = Image("btrfs-val-dir-021", size="128M", purpose="A folder with three files whose size field is 0", kernel_warnings_expected=True)
    with im.case("BTRFS-VAL-DIR-021", "Takes the folder for empty by its size. Right: three files."):
        im.vm("mkdir", "@/d")
        for name, size in (("zebra", 100), ("apple", 5000), ("mango", 200)):
            im.w(f"/d/{name}", size)
        im.ed("inode of path /cases/BTRFS-VAL-DIR-021/d", "size@16", "u64 0")


folder_size_zero()
