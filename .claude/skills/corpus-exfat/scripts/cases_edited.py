"""Valid forms in one volume: a folder for each case, with the edits of its record moved into it; and the volumes that a form of their own needs.
A record's edit counts entries from the root of a plain volume, where the formatter's four entries come first; in a case's folder they start at 0."""
import re
import struct

import exfatread
import records

FOUR = ["mkfs.exfat", "-c", "4096"]
HIGH = 3000                                                    # free clusters far behind what a small volume's files take


def moved(folder, args):
    """The field editor's arguments of a record with its paths below a case's folder."""
    top = f"/cases/{folder}"

    def one(a):
        a = re.sub(r"directory entry (\d+) of the directory of path /$", lambda m: f"directory entry {int(m[1]) - 4} of the directory of path {top}", a)
        return re.sub(r"(of path )(/.+)$", lambda m: m[0] if m[2].startswith("/cases") else m[1] + top + m[2], a)
    return [one(a) for a in args]


def hexed(units):
    return struct.pack(f"<{len(units)}H", *units).hex()


def renamed(path, units):
    """Edits that give a path another name of the same length, its hash and the set's checksum."""
    names = [x for k in range(0, len(units), 15) for x in (f"File Name entry {k // 15 + 1} of path {path}", "FileName@2", hexed(units[k:k + 15]))]
    return [*names, f"Stream Extension entry of path {path}", "NameHash@4", f"u16le {exfatread.name_hash(units, exfatread.default_table())}",
            "--sums", f"set of path {path}"]


def images(m):
    dl = m.dl
    recs = records.load()
    shows = lambda c: m.shows(recs[c])  # noqa: E731

    def pack(slug, cases, purpose, **k):
        im = dl.Image(slug, [*FOUR, "-L", "CORPUS"], purpose=purpose, **k)
        for c in cases:                                        # a folder's own name: files of the image that no case has
            im.case(c, shows(c)) if c in recs else im.bare(c)
        return im

    def edit(im, cid, k=0, sums=()):
        args = records.edits(cid, records.routes(recs[cid])[k])
        for s in sums:
            args += ["--sums", s]
        with im.case(cid):
            im.ed(*moved(dl.folder(cid), args))

    # ---- what fsck.exfat leaves alone
    quiet = ["EXFAT-ATTR-002", "EXFAT-NAME-003", "EXFAT-VAL-NAME-003", "EXFAT-VAL-ENTRY-004", "EXFAT-VAL-ENTRY-005", "EXFAT-SET-005", "EXFAT-SET-006", "EXFAT-VAL-ENTRY-007",
             "EXFAT-VAL-TIME-001", "EXFAT-VAL-TIME-003", "EXFAT-VAL-TIME-004", "EXFAT-VAL-TIME-006", "EXFAT-VAL-TIME-007"]
    im = pack("exfat-val-sets-edited-quiet", quiet, "entry sets with rare but valid contents, a folder for each: reserved bits, vendor entries, long sets, odd names and times", mount=["iocharset=utf8", "keep_last_dots"])
    with im.bare("EXFAT-ATTR-002"):
        im.w("a08", 100)
        im.w("a00", 100)
        im.vm("$OPS", "attr", "@/a08", "0x20")
        im.vm("$OPS", "attr", "@/a00", "0x00")
    with im.bare("EXFAT-NAME-003"):
        im.w("axb", 100)
        im.w("plain.txt", 100)
    with im.case("EXFAT-VAL-NAME-003", forms=["name.dot_twin"]):
        for n in ("  two leading", "two trailing  ", "one period_", "three periods___", "pair.txt", "pair.txt_"):
            im.w(n, 200 if n == "pair.txt_" else 100)
    with im.case("EXFAT-VAL-ENTRY-004"):
        im.vm("mkdir", "@/d")
        im.w("d/f.txt", 100)
    with im.case("EXFAT-VAL-ENTRY-005"):
        im.vm("mkdir", "@/d")
        im.names("d", 0, 86, "f%03d")
        im.names("d", 0, 85, "f%03d", remove=True)
        im.vm("sync")
        im.w("d/long.bin", 100)
    with im.bare("EXFAT-SET-005"):
        im.w("hello.txt", 100)
    with im.bare("EXFAT-SET-006"):
        im.w("frag.bin", ranges="0:4096")
        im.w("one.bin", 100)
        im.w("frag.bin", ranges="4096:4096")
    with im.case("EXFAT-VAL-ENTRY-007"):
        im.vm("mkdir", "@/d")
        im.names("d", 1, 43, "f%02d")
    with im.case("EXFAT-VAL-TIME-001"):
        im.w("t", 100)
    with im.case("EXFAT-VAL-TIME-003", forms=["time.edge=low", "time.edge=high"]):
        im.w("lo", 100)
        im.w("hi", 100)
    with im.case("EXFAT-VAL-TIME-004"):
        for n, t in (("m001", "56.010"), ("m100", "57.000"), ("m125", "57.256"), ("m199", "57.990"), ("cr", "56.000")):
            im.w(n, 100)
            im.vm("touch", "-d", f"2024-06-15 12:34:{t} UTC", f"@/{n}")
    with im.case("EXFAT-VAL-TIME-006"):
        for n in ("p1545", "m1600", "m0015"):
            im.w(n, 100)
    with im.case("EXFAT-VAL-TIME-007"):
        im.w("a", 100)
        im.vm("touch", "-d", "2024-06-15 12:00:00 UTC", "@/a")
    im.ed("File entry of path /cases/EXFAT-ATTR-002/a08", "FileAttributes@4", "u16le 0xFFE8", "File entry of path /cases/EXFAT-ATTR-002/a00", "FileAttributes@4", "u16le 0x0008", "--sums", "set of path /cases/EXFAT-ATTR-002/a08", "--sums", "set of path /cases/EXFAT-ATTR-002/a00")
    with im.bare("EXFAT-NAME-003"):
        im.ed(*renamed("/cases/EXFAT-NAME-003/axb", [0x61, 0xD800, 0x62]))
    with im.case("EXFAT-VAL-NAME-003"):                                  # the driver opens a name that ends in a period (keep_last_dots) and makes none
        for n in ("one period_", "three periods___", "pair.txt_"):
            im.ed(*renamed(f"/cases/EXFAT-NAME-004/{n}", [ord(c) for c in n.replace("_", ".")]))
    with im.case("EXFAT-VAL-ENTRY-004"):
        a = moved("EXFAT-SET-003", records.edits("EXFAT-VAL-ENTRY-004", records.routes(recs["EXFAT-VAL-ENTRY-004"])[0]))
        swap = {"cluster 8": f"cluster {HIGH}", "cluster 9": f"cluster {HIGH + 1}", "u32le 8": f"u32le {HIGH}", "u32le 9": f"u32le {HIGH + 1}",
                "allocation bitmap byte of cluster 2": f"allocation bitmap byte of cluster {HIGH}", "u8 0xFF": "u8 0xC0"}
        im.ed(*[swap.get(x, x) for x in a])
    edit(im, "EXFAT-VAL-ENTRY-005")
    im.ed("File entry of path /cases/EXFAT-SET-005/hello.txt", "Reserved1@6", "A5 x 2", "File entry of path /cases/EXFAT-SET-005/hello.txt", "Reserved2@25", "A5 x 7", "Stream Extension entry of path /cases/EXFAT-SET-005/hello.txt", "Reserved1@2", "A5 x 1", "Stream Extension entry of path /cases/EXFAT-SET-005/hello.txt", "Reserved2@6", "A5 x 2", "Stream Extension entry of path /cases/EXFAT-SET-005/hello.txt", "Reserved3@16", "A5 x 4", "File Name entry 1 of path /cases/EXFAT-SET-005/hello.txt", "GeneralSecondaryFlags@1", "u8 0xFC", "--sums", "set of path /cases/EXFAT-SET-005/hello.txt")
    im.ed("Stream Extension entry of path /cases/EXFAT-SET-006/frag.bin", "GeneralSecondaryFlags@1", "u8 0xFD", "--sums", "set of path /cases/EXFAT-SET-006/frag.bin")
    for c in ("EXFAT-VAL-ENTRY-007", "EXFAT-VAL-TIME-001"):
        edit(im, c)
    edit(im, "EXFAT-VAL-TIME-003")
    with im.case("EXFAT-VAL-TIME-004"):
        p = "/cases/EXFAT-TIME-004/cr"
        im.ed(f"File entry of path {p}", "Create10msIncrement@20", "u8 125", "--sums", f"set of path {p}")
    with im.case("EXFAT-VAL-TIME-006"):
        # what exfat-fuse stores for 2024-06-15 12:00:00 UTC in each zone: local time, the offset in all three
        for n, stamp, zone in (("p1545", 0x58D01DA0, 0xBF), ("m1600", 0x58CEA000, 0xC0), ("m0015", 0x58CF5DA0, 0xFF)):
            p = f"/cases/EXFAT-TIME-006/{n}"
            im.ed(f"File entry of path {p}", "LastModifiedTimestamp@12", f"u32le {stamp}", f"File entry of path {p}", "LastAccessedTimestamp@16", f"u32le {stamp}",
                  f"File entry of path {p}", "LastModified10msIncrement@21", "u8 0", f"File entry of path {p}", "UtcOffsets@22", f"u8 {zone} u8 {zone} u8 {zone}", "--sums", f"set of path {p}")
    edit(im, "EXFAT-VAL-TIME-007")

    top, part = "/cases/EXFAT-", records.part
    im.extra["content"] = {f"{top}NAME-003/axb": None}
    for old, size in (("one period_", 100), ("three periods___", 100), ("pair.txt_", 200)):
        p = f"{top}NAME-004/{old}"
        im.extra["content"].update({p: None, p.replace("_", "."): [part(0, size, p)]})

    # ---- what fsck.exfat changes
    im = pack("exfat-val-sets-edited-repaired", ["EXFAT-CHAIN-008", "EXFAT-VAL-DIR-010", "EXFAT-VAL-FILE-005", "EXFAT-VAL-ENTRY-006", "EXFAT-SET-009"], "valid forms that fsck.exfat takes for damage and repairs, a folder for each")
    for c in (im.bare("EXFAT-CHAIN-008"), im.case("EXFAT-VAL-FILE-005")):
        with c:
            im.pieces(3, 4096, "a", "b")
    with im.case("EXFAT-VAL-DIR-010"):
        im.vm("mkdir", "@/d")
        im.names("d", 1, 6, "f%d")
    with im.case("EXFAT-VAL-ENTRY-006"):
        im.w("hello.txt", 100)
    with im.bare("EXFAT-SET-009"):
        for n in ("gone.txt", "keep1.txt", records.LONG, "keep2.txt"):
            im.w(n, 100)
            im.vm("sync")
        im.vm("rm", "@/gone.txt", "@/" + records.LONG)
    im.ed("Stream Extension entry of path /cases/EXFAT-CHAIN-008/a", "ValidDataLength@8", "u64le 4096", "Stream Extension entry of path /cases/EXFAT-CHAIN-008/a", "DataLength@24", "u64le 4096", "--sums", "set of path /cases/EXFAT-CHAIN-008/a")
    edit(im, "EXFAT-VAL-FILE-005")
    edit(im, "EXFAT-VAL-DIR-010", sums=["set at entry 6 of path /d"])
    edit(im, "EXFAT-VAL-ENTRY-006")
    im.ed("directory entry 6 of the directory of path /cases/EXFAT-SET-009", "EntryType@0", "u8 0xC2", "directory entry 6 of the directory of path /cases/EXFAT-SET-009", "GeneralSecondaryFlags@1", "u8 0x00", "directory entry 6 of the directory of path /cases/EXFAT-SET-009", "unknown bytes@2", "5A x 30", "File entry of path /cases/EXFAT-SET-009/keep1.txt", "SecondaryCount@1", "u8 3", "--sums", "set of path /cases/EXFAT-SET-009/keep1.txt")
    p = top + "CHAIN-008/a"
    im.extra["content"] = {p: [part(0, 4096, p)], top + "FILE-005/a": [], top + "SET-009/keep1.txt": None}

    # ---- a volume with the forms of its own, plain: entries and clusters as the records count them
    def plain(slug, fmt, size, purpose, *cases, **k):
        im = dl.Image(slug, fmt, size, plain=True, purpose=purpose, **k)
        for c in cases:
            im.case(c, shows(c), root=True)
        return im

    def record(im, cid, k=0, sums=()):
        args = records.edits(cid, records.routes(recs[cid])[k])
        for s in sums:
            args += ["--sums", s]
        with im.case(cid, shows(cid), root=True):
            im.ed(*args)

    im = plain("exfat-val-small-clusters", ["mkfs.exfat", "-c", "512", "-L", "CORPUS"], "16M", "clusters of 512 bytes: a bitmap of seven clusters, and names of 255 characters over three clusters of the root",
               "EXFAT-VAL-BITMAP-003", "EXFAT-VAL-NAME-001")
    im.w("/frag", ranges="0:4096")
    im.w("/spacer", 4096)
    im.w("/frag", ranges="4096:4096")
    im.w("/empty-16-chars__", 0)
    im.w("/" + "a" * 255, 4096)
    im.w("/" + "\u4e2d" * 255, 4096)
    records.small_bitmap(im)

    im = plain("exfat-val-bitmap-005", [*FOUR, "-L", "CORPUS"], "16M", "the allocation bitmap lies at cluster 100, and a file in cluster 2")
    record(im, "EXFAT-VAL-BITMAP-005")
    im.w("/first.bin", 4096)
    im.w("/a.bin", ranges="0:8192")
    im.w("/b.bin", 4096)
    im.w("/a.bin", ranges="8192:8192")

    im = plain("exfat-val-cluster-32m", ["mkfs.exfat", "-c", "32M"], "512M", "the largest cluster size, and a folder of 256 MB", "EXFAT-VAL-BOOT-002")
    im.vm("mkdir", "$MOUNT/d")
    im.names("/d", 1, 3, "f%d")
    im.vm("fallocate", "-l", str(7 << 25), "$MOUNT/hold")      # clusters 6 to 12, which the folder gets
    im.w("/small.bin", 1000)
    im.w("/two.bin", ranges=f"0:4096,{1 << 25}:4096")
    im.vm("sync")
    im.vm("rm", "$MOUNT/hold")
    with im.case("EXFAT-VAL-DIR-009", shows("EXFAT-VAL-DIR-009"), root=True):
        im.ed("Stream Extension entry of path /d", "ValidDataLength@8", f"u64le {1 << 28}", "Stream Extension entry of path /d", "DataLength@24", f"u64le {1 << 28}",
              "allocation bitmap", "bits of clusters 2 to 15@0", "FF 3F", "--sums", "set of path /d")

    im = plain("exfat-val-partition-offset", ["mkexfatfs", "-i", "0x12345678", "-s", "8", "-p", "2048", "-n", "AB\udced\udca0\udc80CD"], "16M",
               "a volume that says it starts at sector 2048 of a disk, with a label that is no valid UTF-16", "EXFAT-VAL-BOOT-003", "EXFAT-VAL-LABEL-010")
    im.w("/frag.bin", ranges="0:4096")
    im.w("/one.bin", 100)
    im.w("/frag.bin", ranges="4096:4096")

    head, tail = 1 << 21, 4219                                 # a reader that cuts the place of `behind` to 32 bits lands in the head of big
    im = dl.Image("exfat-val-large-bytes", ["mkfs.exfat", "-c", "128K", "-L", "CORPUS"], "6G", purpose="a file above 4 GiB, and one whose clusters lie past byte 2^32 of the volume")
    im.case("EXFAT-VAL-FILE-003", shows("EXFAT-VAL-FILE-003"))
    im.case("EXFAT-VAL-BOOT-004", shows("EXFAT-VAL-BOOT-004"))
    with im.case("EXFAT-VAL-FILE-003"):
        im.pieces(2, 131072, "frag", "other")
        im.w("big", head)
        im.vm("truncate", "-s", str(1 << 32), "@/big")
        im.w("tail", tail)                                     # its cluster is the one behind big, which takes it over with its bytes
        im.vm("sync")
        im.vm("rm", "@/tail")
        im.vm("sync")
        im.vm("truncate", "-s", str((1 << 32) + tail), "@/big")
    with im.case("EXFAT-VAL-BOOT-004", forms=["alloc.over_4g"]):
        im.pieces(2, 131072, "behind", "between")
    big = "/cases/EXFAT-FILE-003/big"
    with im.case("EXFAT-VAL-FILE-003"):
        im.ed(f"Stream Extension entry of path {big}", "ValidDataLength@8", f"u64le {(1 << 32) + tail}", "--sums", f"set of path {big}")
    im.extra["content"] = {big: [{"offset": 0, "length": head, "kind": "content", "identity": big}, {"offset": head, "length": (1 << 32) - head, "kind": "zero"},
                                 {"offset": 1 << 32, "length": tail, "kind": "content", "identity": big[:-3] + "tail", "at": 0}]}

    # a reader that cuts the number of a cluster, a sector or a byte lands in /old, which is not zero
    old = 1 << 20
    im = dl.Image("exfat-val-large-sectors", ["mkfs.exfat", "-L", "CORPUS"], "3T", purpose="files whose clusters lie past sector 2^32 of the volume")
    with im.case("EXFAT-VAL-BOOT-004", shows("EXFAT-VAL-BOOT-004"), forms=["alloc.over_sectors"]):
        im.w("old", old)
        im.vm("truncate", "-s", str((2048 << 30) - old), "@/filler")
        im.pieces(2, 131072, "behind", "between")
        im.vm("rm", "@/filler")

    im = plain("exfat-val-chain-005", ["mkfs.exfat", "-c", "512", "-L", "HIGH"], "132G", "files in clusters above 2^28: a reader that drops the top four bits, as of FAT32, lands in /old", "EXFAT-VAL-CHAIN-005")
    im.w("/old", old)
    im.vm("fallocate", "-l", str((512 << 28) - old), "$MOUNT/fill")
    im.pieces(3, 512, "/a", "/b")
    im.vm("rm", "$MOUNT/fill")

    im = plain("exfat-val-chain-009", ["mkfs.exfat", "-c", "512", "-L", "HIGHFAT"], str(1040 << 30), "a file in clusters above 2^31, whose FAT entries lie past byte 2^32 of the FAT", "EXFAT-VAL-CHAIN-009")
    im.vm("fallocate", "-l", "1099241112064", "$MOUNT/fill")
    im.w("/big.bin", ranges="0:1024")
    im.vm("sync")
    im.w("/x.bin", 512)
    im.vm("sync")
    im.w("/big.bin", ranges="1024:1024")
    im.vm("rm", "$MOUNT/fill")

    im = plain("exfat-val-boot-sectors-used", [*FOUR, "-P", "mbr"], "16M", "bytes in the boot region that the volume does not need: a partition entry, flash parameters; and no label", "EXFAT-VAL-BOOT-010", "EXFAT-VAL-LABEL-006")
    im.abc()
    im.w("/oem.txt", 100)
    record(im, "EXFAT-VAL-BOOT-018", sums=["main", "backup"])

    im = plain("exfat-val-smallest-volume", ["mkfs.exfat", "-b", "4096", "-c", "4096", "-L", "Vol \u00e9\u20ac\U0001d11ez"], "1M", "the smallest volume that the format allows, its label with a surrogate pair", "EXFAT-VAL-BOOT-011", "EXFAT-VAL-LABEL-004")
    im.abc()

    im = plain("exfat-val-heap-unaligned", ["mkfs.exfat", "-b", "512", "-c", "32K", "-L", "  MY DISK "], "16M", "the cluster heap starts at no multiple of the cluster size, and the label has spaces around it", "EXFAT-VAL-BOOT-012", "EXFAT-VAL-LABEL-009")
    im.abc(32768)

    im = plain("exfat-val-full-run", [*FOUR, "-L", "SHORT"], "16M", "a full volume: a run that ends in the last cluster, and a chain that goes back to lower ones; old characters behind the label", "EXFAT-VAL-CHAIN-002")
    im.w("/early", 8192)
    im.w("/pad", 245760)
    im.w("/f", 4096)
    im.vm("fallocate", "-l", str((3583 - 69) * 4096), "$MOUNT/fill")
    with im.case("EXFAT-VAL-CHAIN-004", shows("EXFAT-VAL-CHAIN-004"), root=True, forms=["alloc.last_cluster & stream.nofat"]):
        im.w("/last", 10000)
    im.vm("rm", "$MOUNT/early")
    im.w("/f", ranges="4096:8192")
    record(im, "EXFAT-VAL-LABEL-005", 0)

    im = plain("exfat-val-full-chain", [*FOUR, "-L", "GAP"], str(16781312 + 2048), "a cluster count that is no multiple of eight, with a chain in the last cluster, unused bits set in the bitmap, spare FAT sectors and sectors behind the heap", "EXFAT-VAL-BOOT-005")
    im.w("/early.bin", 16384)
    im.w("/a.bin", ranges="0:8192")
    im.w("/b.bin", 4096)
    im.w("/a.bin", ranges="8192:8192")
    im.vm("fallocate", "-l", str((3584 - 15) * 4096), "$MOUNT/fill.bin")
    with im.case("EXFAT-VAL-CHAIN-004", shows("EXFAT-VAL-CHAIN-004"), root=True, forms=["alloc.last_cluster & !stream.nofat"]):
        im.w("/p.bin", ranges="0:4096")
        im.w("/q.bin", 4096)
        im.w("/p.bin", ranges="4096:4096")
    im.vm("rm", "$MOUNT/early.bin")
    im.ed("allocation bitmap byte of cluster 3586", "BitmapEntry and Reserved bits@0", "ff")

    im = plain("exfat-val-fat-reserved-values", [*FOUR, "-L", "SHORT"], "16M", "values of the FAT that belong to no file: another media byte, a bad cluster; and an empty label over old characters")
    im.pieces(3, 4096, "/a", "/b")
    record(im, "EXFAT-VAL-CHAIN-006")
    record(im, "EXFAT-VAL-CHAIN-008")
    record(im, "EXFAT-VAL-LABEL-005", 1)

    im = plain("exfat-val-large-folders", ["mkfs.exfat"], "64M", "a root of several clusters, and a folder of more than 65536 entries", "EXFAT-VAL-DIR-008")
    records.long_root(im)
    with im.case("EXFAT-VAL-DIR-007", shows("EXFAT-VAL-DIR-007"), root=True):
        im.vm("mkdir", "$MOUNT/d")
        im.names("/d", 0, 21999, "f%05d")
        im.names("/d", 10, 20999, "f%05d", remove=True)        # the files in view are the first ones and those on both sides of entry 65536

    im = plain("exfat-val-label-007", FOUR, "16M", "a root without a label entry")
    im.abc()
    record(im, "EXFAT-VAL-LABEL-007")

    im = plain("exfat-val-label-full", [*FOUR, "-L", "ELEVENCHARS", "-U", records.GUID], "16M", "a volume GUID, and a label of eleven characters with others behind it", "EXFAT-VAL-LABEL-001")
    im.abc()
    with im.case("EXFAT-VAL-LABEL-003", shows("EXFAT-VAL-LABEL-003"), root=True):
        im.ed("volume label entry of the root", "Reserved@24", "5700580059005a00")

    im = dl.Image("exfat-dmg-boot-034", [*FOUR, "-L", "GAP"], "16M", plain=True,
                  purpose="The image ends at 15 MiB, inside a 16 MiB volume: the tail of /c.bin and folder /d lie behind the end (a cut-off image).")
    im.abc()
    with im.case("EXFAT-DMG-BOOT-034", shows("EXFAT-DMG-BOOT-034"), root=True):
        im.w("/c.bin", 13926400)
        im.vm("mkdir", "$MOUNT/d")
        im.w("/d/e.bin", 4096)
        im.host("truncate", "--size", "15728640", "$IMG")
    im.steps[-1]["cut"] = True
    im.extra["content"] = {"/d/e.bin": None}

    im = plain("exfat-val-dir-011", ["mkfs.exfat", "-L", "ORDER"], "64M", "the label, up-case and bitmap entries lie behind the files, the old ones are deleted")
    im.abc()
    record(im, "EXFAT-VAL-DIR-011")

    im = plain("exfat-val-label-008", [*FOUR, "-L", "OLDNAME", "-U", records.GUID], "16M", "a deleted label entry with its old name ahead of the live one, and a deleted volume GUID")
    im.abc()
    with im.case("EXFAT-VAL-LABEL-008", shows("EXFAT-VAL-LABEL-008"), root=True, forms=["label.deleted_before & label.deleted_named", "guid.deleted_named"]):
        im.ed(*records.edits("EXFAT-VAL-LABEL-008", records.routes(recs["EXFAT-VAL-LABEL-008"])[0]))

    im = plain("exfat-val-dir-012", ["mkfs.exfat", "-c", "512", "-L", "LATE"], "16M", "the label, up-case and bitmap entries lie in the second cluster of the root")
    im.w("/a.bin", ranges="0:512")
    im.w("/b.bin", 512)
    im.w("/a.bin", ranges="512:512")
    for n in "cdef":
        im.w(f"/{n}.txt", 100)
    record(im, "EXFAT-VAL-DIR-012")

    im = plain("exfat-val-dir-013", ["mkfs.exfat", "-L", "UNK"], "64M", "unknown benign sets in the root, ahead of the bitmap and up-case entries and between the files")
    im.w("/a.bin", ranges="0:4096")
    im.w("/x.tmp", 16)
    im.w("/b.bin", 4096)
    im.w("/a.bin", ranges="4096:4096")
    im.vm("rm", "$MOUNT/x.tmp")
    record(im, "EXFAT-VAL-DIR-013")

    im = plain("exfat-val-name-005", ["mkfs.exfat", "-L", "UPC", "--upcase=$UPCASE/e9.bin"], "64M", "an up-case table that keeps \u00e9 and \u00c9 apart, and names that only case or normalisation tells apart", "EXFAT-VAL-NAME-005")
    for k, n in enumerate(("\u00e9.txt", "\u00c9.txt", "\U00010428.txt", "\U00010400.txt", "\u00f6.txt", "o\u0308.txt")):
        im.w("/" + n, 100 + k)
