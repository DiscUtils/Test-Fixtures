"""Images of one device whose cases are files, folders, links and attributes. Imported by make-designs.py."""
from designlib import Image


def half(im, name, size, version=None):
    """Half-random contents: each sector is 2048 bytes that do not compress, then zeros, so it shrinks to about a half."""
    im.zeros(name, f"0:{size}")
    im.w(name, ranges=",".join(f"{o}:2048" for o in range(0, size, 4096)), stream=1, version=version)


def one_file():
    im = Image("btrfs-val-one-file", size="128M", purpose="an empty root but for one inline file of five bytes: every tree is as small as it gets")
    with im.case("BTRFS-VAL-TREE-002", "Takes an item's data offset from the start of the block and not from the end of its header: every item is read 101 bytes off, and names, sizes and contents are wrong. Right: one file `a` of 5 bytes."):
        im.w("/a", 5)
    index = "header of dir index of path /cases/BTRFS-TREE-002/a"
    with im.case("BTRFS-VAL-TREE-003", "Scans a block past its item count, until zeros or to its end, and follows deleted items: `a` is listed twice. Right: only the counted items, `a` once.", root=True):
        im.ed("root block of tree 5", "item[15] behind the count@476", f"from {index} @0:25", "root block of tree 5", "item[15].key.offset@485", "u64 3")


def files():
    im = Image("btrfs-val-files-plain", size="256M", purpose="files, folders, links, names, times and attributes as mkfs.btrfs and the driver of today write them")
    case = im.case
    x = lambda n, c: n + c * (255 - len(n))  # noqa: E731

    def used(size):
        """Free space that held the data of a file: the driver takes it again for the next extent."""
        used.n += 1
        im.w(f"$MOUNT/old{used.n}", size, stream=1)
        im.sync()
        im.vm("rm", f"$MOUNT/old{used.n}")
        im.sync()
        im.reopen()
    used.n = 0
    with case("BTRFS-VAL-LINK-005", "Takes the key offset of an INODE_EXTREF item for the parent, or reads only the first record in it: two of the names are missing or have the wrong parent. Right: 124 names in two folders, one inode."):
        im.vm("mkdir", "@/d1")
        im.vm("mkdir", "@/d2")                                 # the two parents' numbers differ in the bits in which the last two names' first letters differ
        im.w("/d1/" + x("000", "x"), 40)
        im.vm("$FSOP", "link-many", "@/d1/" + x("000", "x"), "@/d1", "--count", 60, "--name-len", 255)
        im.vm("$FSOP", "link-many", "@/d1/" + x("000", "x"), "@/d2", "--count", 61, "--name-len", 255)
        im.vm("ln", "@/d1/" + x("000", "x"), "@/d1/" + x("a", "a"))
        im.vm("ln", "@/d1/" + x("000", "x"), "@/d2/" + x("f", "a"))
    with case("BTRFS-VAL-EXTENT-007", "Reads the blocks of a preallocated extent and returns what an earlier file left there. Right: 1 MiB of zeros."):
        used(1 << 20)
        im.vm("fallocate", "-l", 1 << 20, "@/p")
        im.sync()
    with case("BTRFS-VAL-EXTENT-008", "Takes the whole extent for written, or for unwritten, by the first item that names it: old bytes, or zeros in place of data. Right: the 8192 bytes written, zeros around them."):
        used(131072)
        im.vm("fallocate", "-l", 65536, "@/f")
        im.vm("fallocate", "-l", 65536, "@/g")
        im.sync()
        im.w("/f", ranges="16384:8192")
        im.w("/g", ranges="0:8192")
        im.sync()
    with case("BTRFS-VAL-EXTENT-006", "Returns whole extents, and so bytes past the end of the file. Right: each file ends at its inode's size.", forms=["ext.end_inside & inode.size=10000", "ext.inline & inode.size=50"]):
        im.w("/a", 10000)
        im.w("/b", 10000)
        im.sync()
        used(1 << 20)
        im.vm("fallocate", "-n", "-o", 0, "-l", 1 << 20, "@/b")
        im.w("/s", 50)
        im.vm("touch", "@/z")
        im.sync()
    with case("BTRFS-VAL-CSUM-006", "Looks only for a checksum item keyed at the extent's address: it finds none for b.bin, whose sums stand in the item of a.bin. Right: both files read."):
        im.w("/a.bin", 65536)
        im.sync()
        im.w("/b.bin", 65536)
        im.sync()
    with case("BTRFS-VAL-CSUM-008", "Demands a checksum for every sector and refuses a sound file. Right: nosum.bin and nocow.bin read without one."):
        im.w("/sum.bin", 65536)
        im.sync()
        im.remount("nodatasum")
        im.w("/nosum.bin", 65536)
        im.sync()
        im.remount("datasum")
        im.vm("touch", "@/nocow.bin")
        im.vm("chattr", "+C", "@/nocow.bin")
        im.w("/nocow.bin", 65536)
        im.sync()
    with case("BTRFS-VAL-CSUM-009", "Looks up the checksum by the byte of the device and not by the logical address: false errors on sound data. Right: run.bin reads; its chunk lies elsewhere on the device than its address says."):
        im.vm("touch", "@/fill.bin")
        im.vm("chattr", "+C", "@/fill.bin")
        im.w("/fill.bin", 4096)                                # no checksums, so the next file's begin an item
        im.sync()
        im.w("/run.bin", 131072)                               # up to this size the driver puts an extent into the chunk of small ones, not the first
        im.sync()
    with case("BTRFS-VAL-EXTENT-004", "Takes the address of an extent for a byte of the device. Right: 128 KiB, each line with its own offset."):
        im.w("/r", 131072)                                 # so that it lies in the chunk of small ones, whose place on the device is another than its address
        im.sync()
    with case("BTRFS-VAL-CSUM-001", "Computes the checksum with another polynomial, seed or final step, and rejects every block. Right: both files read.", forms=["ext.inline & inode.size=100"]):
        im.w("/data.bin", 1 << 20)
        im.w("/small.txt", 100)
        im.sync()
    with case("BTRFS-VAL-EXTENT-005", "Reads on from the first extent's address, or reads only the first item: wrong bytes or a short file. Right: 256 KiB in four extents that neither rise nor follow each other."):
        for k in (3, 2, 1, 0):
            im.w("/p", ranges=f"{k << 16}:65536")
            im.sync()
            im.w("/x", ranges=f"{3 - k << 16}:65536")
            im.sync()
    with case("BTRFS-VAL-EXTENT-001", "Reads the bytes of an inline item as an address and lengths. Right: 100 bytes, out of the leaf."):
        im.w("/s", 100)
    with case("BTRFS-VAL-EXTENT-010", "Joins the extents, so data after a hole moves forward, or reports the missing item as an error. Right: zeros in the holes.",
              forms=["ext.gaps=1 & !ext.gap_first & !ext.gap_last", "ext.gap_last", "ext.none"]):
        im.w("/front", ranges="65536:8192")
        im.w("/mid", ranges="0:8192,1048576:8192")
        im.w("/tail", 8192)
        im.vm("truncate", "-s", 1 << 20, "@/tail")
        im.vm("truncate", "-s", 1 << 20, "@/all")
    with case("BTRFS-VAL-EXTENT-011", "Ignores the offset field and returns the start of the extent for its later part. Right: each file reads the bytes it had.", forms=["ext.gaps=1 & ext.part>=1"]):
        for f in "ft":
            im.w("/" + f, 65536)
        im.sync()
        im.w("/f", ranges="16384:4096", version=2)
        im.ops("clone", "/f", im.path("/g"), 32768, 0, 8192)
        im.vm("truncate", "-s", 16384, "@/t")
        im.sync()
        im.w("/h", 65536)
        im.sync()
        im.vm("fallocate", "-p", "-o", 16384, "-l", 16384, "@/h")
        im.sync()
    with case("BTRFS-VAL-DIR-001", "Lists the entries by hash too, every name twice, or in another order. Right: zebra, apple, mango, in the order they were made."):
        for n in ("zebra", "apple", "mango"):
            im.vm("touch", "@/" + n)
    with case("BTRFS-VAL-DIR-002", "Hashes the name with the plain CRC-32C and does not find it. Right: each name opens its own file."):
        for n in ("zebra", "apple", "mango"):
            im.w("/" + n, 20)
    with case("BTRFS-VAL-DIR-003", "Compares only the first record of an item that holds three names of one hash: two are reported absent, or open the wrong file. Right: three files."):
        for n in ("@@@@@@@@", "XM[HUXA@", "CCGALCJ@"):
            im.w("$MOUNT/cases/BTRFS-DIR-003/" + n, 20)
    with case("BTRFS-VAL-DIR-004", "Runs on into the next inode's items and lists foreign entries. Right: an empty folder."):
        im.vm("mkdir", "@/empty")
    with case("BTRFS-VAL-DIR-005", "Counts the indexes up from 2 and stops at the first gap. Right: a, d, e."):
        for n in "abcd":
            im.vm("touch", "@/" + n)
        im.vm("rm", "@/b")
        im.vm("mv", "@/c", "@/e")
    with case("BTRFS-VAL-DIR-006", "Takes the entry's type for mode bits or for another system's numbers and lists files as the wrong kind. Right: seven kinds.", forms=[f"inode.type={t}" for t in ("file", "dir", "char", "block", "fifo", "symlink")]):
        im.w("/reg", 20)
        im.vm("mkdir", "@/dir")
        im.vm("mknod", "@/chr", "c", 1, 3)
        im.vm("mknod", "@/blk", "b", 7, 0)
        im.vm("mkfifo", "@/fifo")
        im.vm("$FSOP", "mksock", "@/sock")
        im.vm("ln", "-s", "reg", "@/lnk")
    with case("BTRFS-VAL-DIR-008", "Cuts a name of 255 bytes: the two files, whose names differ in the last byte, become one. Right: both names whole."):
        for c in "12":
            im.w("/" + "a" * 254 + c, 20)
    with case("BTRFS-VAL-DIR-009", "Decodes names as UTF-8 and cannot open them again, or splits and cuts them by the rules of paths on Windows. Right: the stored bytes.", forms=["name.control", "name.special"]):
        im.ops("names", "/", "66ff", "66fe", "c0af", "80", "eda080", "610a62", "011b7f")
        im.vm("mkdir", "@/a")
        for n in ("a/b", "a\\b", "c:d", "e.", "e"):
            im.w("/" + n, 20)
    with case("BTRFS-VAL-DIR-010", "Matches names without regard to case or normalisation and returns one file for several names. Right: five files.", forms=["name.norm_twin"]):
        for n in ("readme", "README", "Readme", "caf\u00e9", "cafe\u0301"):
            im.w("/" + n, 20)
    with case("BTRFS-VAL-DIR-011", "Reports a folder's link count as 2 and one for each folder in it, or stops walking by it. Right: 1 for every folder."):
        im.vm("mkdir", "-p", "@/d/a/deeper", "@/d/b", "@/d/c")
        for d in ("a/deeper", "b", "c"):
            im.w(f"/d/{d}/f", 20)
    with case("BTRFS-VAL-INODE-001", "Reads a field at the wrong place or in the wrong width. Right: mode 0640, uid 100000, gid 200000, 5000 bytes, 2 links."):
        im.w("/f", 5000)
        im.vm("chown", "100000:200000", "@/f")
        im.vm("chmod", "640", "@/f")
        im.vm("ln", "@/f", "@/g")
    with case("BTRFS-VAL-INODE-002", "Masks the mode with 0777 and loses setuid, setgid and sticky. Right: the modes as set.", forms=["inode.perm=4755", "inode.perm=2775 & inode.type=dir", "inode.perm=1777 & inode.type=dir"]):
        for n, m in (("suid", 4755), ("sgid", 2755), ("sticky", 1644), ("all", 7777)):
            im.w("/" + n, 20)
            im.vm("chown", "1000:1000", "@/" + n)
            im.vm("chmod", m, "@/" + n)
        im.vm("mkdir", "@/dsgid", "@/dsticky", "@/dsuid")
        im.vm("chown", "0:2000", "@/dsgid")
        for n, m in (("dsgid", 2775), ("dsticky", 1777), ("dsuid", 4755)):
            im.vm("chmod", m, "@/" + n)
        im.w("/dsgid/child", 20)
        im.vm("mkdir", "@/dsgid/sub")
    with case("BTRFS-VAL-INODE-003", "Computes the blocks of a file from its size. Right: 8 blocks for the sparse file of 1 MiB, 2056 for the file of 4096 bytes with space set aside.", forms=["inode.nbytes_is=more & ext.prealloc>=1"]):
        im.w("/inline", 100)
        im.vm("truncate", "-s", 1 << 20, "@/sparse")
        im.w("/sparse", ranges="524288:4096")
        im.w("/prealloc", 4096)
        im.vm("fallocate", "-n", "-o", 4096, "-l", 1 << 20, "@/prealloc")
    with case("BTRFS-VAL-INODE-004", "Takes the four times in another order. Right: access 2001-09-09, change of content 2004-11-09, the two others of the build."):
        im.vm("touch", "@/t")
        im.vm("sleep", 2)
        im.vm("touch", "-a", "-d", "@1000000000.111111111", "@/t")
        im.vm("touch", "-m", "-d", "@1100000000.222222222", "@/t")
    with case("BTRFS-VAL-INODE-005", "Keeps seconds in 32 bits: a date before 1970 or a wrapped one. Right: 2038-01-19 and 2106-02-07.", forms=["time.after_2038>=1"]):
        im.vm("touch", "-d", "@2147483648.000000001", "@/y2038")
        im.vm("touch", "-d", "@4294967296.000000002", "@/y2106")
    with case("BTRFS-VAL-INODE-006", "Reads seconds as unsigned: a date far ahead. Right: 1960-01-01 and one half second before 1970."):
        im.vm("touch", "-d", "@-315619199.044838400", "@/old")
        im.vm("touch", "-d", "@-0.5", "@/minus1")
    with case("BTRFS-VAL-INODE-010", "Takes the flag bits for those of ext4: immutable is shown as nodump. Right: i, a, d, A, S, D, C on one file each.", forms=[f"inode.flags~{f}" for f in ("append", "nodump", "noatime", "sync", "dirsync", "nodatacow")]):
        for n in ("imm", "app", "nod", "noa", "syn"):
            im.w("/" + n, 100)
        for f, n in (("+i", "imm"), ("+a", "app"), ("+d", "nod"), ("+A", "noa"), ("+S", "syn")):
            im.vm("chattr", f, "@/" + n)
        im.vm("mkdir", "@/dsy")
        im.vm("chattr", "+D", "@/dsy")
        im.vm("touch", "@/cow")
        im.vm("chattr", "+C", "@/cow")
        im.w("/cow", 4096)
    with case("BTRFS-VAL-INODE-013", "Decodes the device number as another system does. Right: 1:3, 8:1, 300:70000, 4095:1048575."):
        for n, t, a, b in (("c13", "c", 1, 3), ("b81", "b", 8, 1), ("cbig", "c", 300, 70000), ("bmax", "b", 4095, 1048575)):
            im.vm("mknod", "@/" + n, t, a, b)
    with case("BTRFS-VAL-LINK-001", "Takes the name from the wrong place of the reference, or the parent from its data: the path of the file is wrong. Right: folders of 255 byte names, 14 deep."):
        top = "@/" + "/".join(x(f"{k:03}", "x") for k in range(1, 15))
        im.vm("mkdir", "-p", top)
        im.w(im.at(top) + "/f", 40)
    with case("BTRFS-VAL-LINK-002", "Reads only the first name of a reference item. Right: a, bb and ccc are one file with 3 links."):
        im.w("/a", 40)
        im.vm("ln", "@/a", "@/bb")
        im.vm("ln", "@/a", "@/ccc")
    with case("BTRFS-VAL-LINK-003", "Stops at the first reference item and loses the name in the other folder. Right: d1/a and d2/bb are one file."):
        im.vm("mkdir", "@/d1", "@/d2")
        im.w("/d1/a", 40)
        im.vm("ln", "@/d1/a", "@/d2/bb")
    with case("BTRFS-VAL-LINK-004", "Reads only INODE_REF, or reads INODE_EXTREF with its layout: names missing or garbled. Right: 62 names, one inode."):
        im.w("/" + x("first", "x"), 40)
        im.vm("$FSOP", "link-many", "@/" + x("first", "x"), "@", "--count", 62, "--name-len", 255)
    with case("BTRFS-VAL-LINK-006", "Finds no INODE_REF and reports a file without a name. Right: two names, both in INODE_EXTREF."):
        im.w("/" + x("first", "x"), 40)
        im.vm("$FSOP", "link-many", "@/" + x("first", "x"), "@", "--count", 60, "--name-len", 255)
        im.vm("$FSOP", "link-many", "@/" + x("first", "x"), "@", "--count", 4, "--name-len", 255, "--prefix", "z")
        im.vm("$FSOP", "unlink-many", "@", "--count", 60, "--name-len", 255)
        im.vm("rm", "@/" + x("first", "x"))
    with case("BTRFS-VAL-SYMLINK-001", "Returns the item's header with the target, or bytes past its end. Right: `target` and `../some/longer/relative/path`."):
        im.w("/target", 40)
        im.vm("ln", "-s", "target", "@/link")
        im.vm("ln", "-s", "../some/longer/relative/path", "@/link2")
    with case("BTRFS-VAL-SYMLINK-005", "Decodes the target as UTF-8, or takes the size for a count of characters. Right: the 11 stored bytes."):
        im.ops("symlink", "/l", "64c3a92fe697a52dfffe80")
    with case("BTRFS-VAL-SYMLINK-006", "Follows one link and returns the next one's target as contents, or follows the loop for ever. Right: l3 gives the 100 bytes of f; a and b end with an error."):
        im.w("/f", 100)
        for to, n in (("f", "l1"), ("l1", "l2"), ("l2", "l3"), ("b", "a"), ("a", "b")):
            im.vm("ln", "-s", to, "@/" + n)
    with case("BTRFS-VAL-XATTR-001", "Reads the value as part of the name, or changes the name's prefix. Right: user.color = blue, and trusted.origin = lab."):
        im.w("/u", 40)
        im.w("/t", 40)
        im.vm("setfattr", "-n", "user.color", "-v", "blue", "@/u")
        im.vm("setfattr", "-n", "trusted.origin", "-v", "lab", "@/t")
    with case("BTRFS-VAL-XATTR-003", "Reads only the first entry of an item that holds two names of one hash. Right: both attributes."):
        im.vm("touch", "@/c")
        im.vm("setfattr", "-n", "user.ccaoacux", "-v", "first", "@/c")
        im.vm("setfattr", "-n", "user.wcjifoae", "-v", "second-value", "@/c")
    with case("BTRFS-VAL-XATTR-004", "Reports an empty value as no attribute, or cuts a value at its NUL. Right: four attributes, one of no bytes."):
        im.w("/v", 40)
        for n, v in (("user.empty", ""), ("user.bin", "00410000ff00"), ("security.capability", "0100000200200000000000000000000000000000"), ("security.selinux", "73797374656d5f753a6f626a6563745f723a6574635f743a733000")):
            im.ops("setxattr", "/v", n.encode().hex(), v or "-")
    with case("BTRFS-VAL-XATTR-006", "Keeps the length of a name in a signed byte, or decodes it. Right: two names of 255 bytes."):
        im.vm("touch", "@/n")
        im.vm("setfattr", "-n", "user." + "n" * 250, "-v", "ascii", "@/n")
        im.vm("setfattr", "-n", "user." + "\u00e9" * 125, "-v", "utf8", "@/n")
    with case("BTRFS-VAL-XATTR-008", "Reads the ACL in the layout of ext4, or only the access ACL. Right: the entries as set.", forms=["xattr.default_acl & inode.type=dir"]):
        im.vm("touch", "@/f")
        im.vm("chmod", "640", "@/f")
        im.vm("setfacl", "-m", "u:1001:rw-,g:2002:r--", "@/f")
        im.vm("mkdir", "@/d")
        im.vm("chmod", "750", "@/d")
        im.vm("setfacl", "-d", "-m", "u:1001:rwx", "@/d")
        im.vm("touch", "@/d/child")
        im.vm("mkdir", "@/d/sub")
    with case("BTRFS-VAL-XATTR-009", "Decodes attribute names as UTF-8: a name with other bytes, or two names in one. Right: two names, byte for byte."):
        im.vm("touch", "@/x")
        im.ops("setxattr", "/x", "757365722efffe", b"first".hex())
        im.ops("setxattr", "/x", "757365722efeff", b"second".hex())
    with case("BTRFS-VAL-TREE-001", "Reads one child of a node, or its pointers in the stride of items. Right: 200 empty files.", root=True):
        im.vm("$FSOP", "fill", "$MOUNT/many", "--count", 200, "--seed", "$SEED", "--identity-root", "/many")
        im.sync()
    with case("BTRFS-VAL-TREE-007", "Expects every block to have the generation of its parent and rejects sound ones. Right: all 200 files, one with mode 0600.", root=True):
        im.vm("chmod", "600", "$MOUNT/many/f100")
        im.sync()
    with case("BTRFS-VAL-SUPER-002", "Takes the roots of a backup slot and shows an older state. Right: only the last of the files f1 to f6.", root=True):
        for k in range(1, 7):
            im.vm("touch", f"$MOUNT/f{k}")
            if k > 1:
                im.vm("rm", f"$MOUNT/f{k - 1}")
            im.sync()
        for m in ("600", "644"):                               # commits, until neither the first slot nor the last is the newest
            im.vm("chmod", m, "$MOUNT/f6")
            im.sync()
    im.case("BTRFS-VAL-RAID-002", "Takes the two stripes of a DUP chunk for striping, or for two devices. Right: the first is a whole copy.", root=True)
    im.case("BTRFS-VAL-SUBVOL-001", "Lists every root item as a subvolume. Right: none beside the top level.", root=True)


def compressed():
    im = Image("btrfs-val-compressed-kinds", ["-L", "stale-bytes-of-an-earlier-longer-label-0123456789-0123456789"], purpose="compressed extents of the three algorithms, inline ones too, and a label that covers an older longer one")
    case = im.case
    forced = lambda how: im.remount(f"compress-force={how}")  # noqa: E731
    with case("BTRFS-VAL-COMPRESS-001", "Returns the stored bytes, or takes them for deflate without a zlib header, or stumbles over the zeros behind the stream. Right: 128 KiB and 16 KiB as written."):
        forced("zlib")
        half(im, "/f", 131072)
        half(im, "/g", 16384)
        im.sync()
    with case("BTRFS-VAL-COMPRESS-005", "Decodes one stream for the whole file, or the later ones with the first one's algorithm. Right: each 128 KiB from its own stream.", forms=["comp.extents=3 & comp.kinds~zlib & comp.kinds~lzo & comp.kinds~zstd"]):
        half(im, "/f", 524288)
        im.sync()
        im.zeros("/m", "0:131072")
        for k, how in enumerate(("zlib", "lzo", "zstd")):
            forced(how)
            if k:
                im.zeros("/m", f"{k << 17}:131072")
            im.w("/m", ranges=",".join(f"{o}:2048" for o in range(k << 17, k + 1 << 17, 4096)), stream=1)
            im.sync()
    with case("BTRFS-VAL-COMPRESS-006", "Applies the item's offset to the address on the disk, or ignores it after decompressing. Right: f holds blocks 1, 2, 0, 1 of src; g has new bytes in its third block only."):
        forced("zlib")
        half(im, "/src", 16384)
        half(im, "/g", 131072)
        im.sync()
        im.ops("clone", "/src", im.path("/f"), 4096, 0, 8192)
        im.ops("clone", "/src", im.path("/f"), 0, 8192, 8192)
        im.w("/g", ranges="8192:4096", stream=1, version=2)
        im.sync()
    with case("BTRFS-VAL-COMPRESS-008", "Returns an inline item's stream as contents, or takes ram_bytes for the length of the stored data. Right: 4000 and 4096 bytes.", forms=[f"comp.inline={k} & inode.size={n}" for k in ("zlib", "lzo", "zstd") for n in (4000, 4096)]):
        for how in ("zlib", "lzo", "zstd"):
            forced(how)
            im.w(f"/i-{how}", 4000)
            im.w(f"/j-{how}", 4096)
            im.sync()
    with case("BTRFS-VAL-COMPRESS-002", "Restarts the LZO segments at each sector, or takes the first length for a segment. Right: 128 KiB as written."):
        forced("lzo")
        half(im, "/f", 131072)
        im.sync()
    with case("BTRFS-VAL-COMPRESS-003", "Reads a segment's length over the end of a sector, where up to three bytes are padding: garbage from the next segment on. Right: f reads its random bytes, then zeros.", forms=["comp.lzo_padded>=1 & inode.size=131072"]):
        for n, name in ((4056, "/f"), (4008, "/g")):
            size = 131072 if name == "/f" else 8192
            at = 0 if name == "/f" else 4096
            im.zeros(name, f"0:{size}")
            im.w(name, ranges=f"{at + 4096 - n}:{n}", stream=1)
        im.sync()
    with case("BTRFS-VAL-COMPRESS-011", "Gives a segment one sector of room: one of a sector that does not compress is longer. Right: random bytes in the second sector, zeros around them."):
        im.zeros("/f", "0:131072")
        im.w("/f", ranges="4096:4096", stream=1)
        im.sync()
    with case("BTRFS-VAL-COMPRESS-004", "Asks for the frame to end where the extent ends. Right: 128 KiB as written."):
        forced("zstd")
        half(im, "/f", 131072)
        im.sync()
    with case("BTRFS-VAL-COMPRESS-010", "Decides by the lengths, which are equal here, that nothing is compressed and returns the stream. Right: 6000 bytes and zeros."):
        im.remount("compress=no")
        im.vm("$OPS", "encoded", "@/e", 8192, 6000, 6, "--root", "$MOUNT", "--seed", "$SEED", "--stream", 1)
        im.sync()
    with case("BTRFS-VAL-INODE-011", "Decides by the inode's flag whether data is compressed. Right: a has the flag and plain data, b compressed data without it.", forms=["inode.flags~compress & !comp.zlib"]):
        im.w("/a", 1 << 20)
        im.sync()
        im.vm("chattr", "+c", "@/a")
        im.vm("touch", "@/b")
        im.vm("chattr", "+c", "@/b")
        im.w("/b", 1 << 20)
        im.sync()
        im.vm("chattr", "-c", "+m", "@/b")
    with case("BTRFS-VAL-SUPER-005", "Returns all 256 bytes of the label, or decodes them as ASCII. Right: the 15 bytes up to the first NUL.", root=True):
        im.vm("btrfs", "filesystem", "label", "$MOUNT", "\u00dcn\u00efc\u00f8d\u00e9 \u2713")


one_file()
files()
compressed()
