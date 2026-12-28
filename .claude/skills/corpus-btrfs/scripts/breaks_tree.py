"""The broken images of the rules about names, files, subvolumes, streams, links, inodes, attributes, symlinks and verity: BASES and BREAKS as in breaks.py; a fourth value of a break is what its design says besides.
Imported by make-designs.py."""
from cases_files import half
from designlib import Image

LONG = "a" * 254 + "1"
SHARED = ("@@@@@@@@", "XM[HUXA@", "CCGALCJ@")                  # three names of one hash
EXTREFS = [f"{n:03d}" + "x" * 252 for n in (61, 62)]           # the names that stay of 63


def image(slug, options=(), mount=(), **k):
    return Image(slug, options, size="128M", mount=mount, plain=True, **k)


def long_name(slug, **k):
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/d")
    im.w(f"/d/{LONG}", 100)
    im.w("/d/next", 100)
    return im


def small_text(slug, **k):
    """DIR-006: a folder of three files with some bytes in each."""
    im = image(slug, **k)
    im.w("/keep", 100)
    im.vm("mkdir", "$MOUNT/d")
    for n in ("zebra", "apple", "mango"):
        im.w(f"/d/{n}", 100)
    return im


def same_number(slug, **k):
    """DIR-008: a folder and a subvolume of one number, each with a file."""
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/d")
    im.w("/d/inner", 100)
    for n in "abs":
        im.vm("btrfs", "subvolume", "create", f"$MOUNT/{n}")
    im.w("/s/f", 100)
    return im


def gone(slug, **k):
    """DIR-005: a folder whose second file is removed again; the inode after the gap has a mode, a time and a size of its own."""
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/d")
    im.w("/d/a", 300)
    im.w("/d/b", 300)
    im.w("/d/e", 5000)
    im.vm("mkdir", "$MOUNT/d/d")
    im.vm("rm", "$MOUNT/d/b")
    im.vm("chmod", "0600", "$MOUNT/d/e")
    im.vm("touch", "-d", "@1000000000", "$MOUNT/d/e")
    return im


def shared_hash(slug, **k):
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/d")
    for n in SHARED:
        im.w(f"/d/{n}", 100)
    return im


def deep(slug, **k):
    """LINK-001: a file three folders down."""
    im = image(slug, **k)
    im.vm("mkdir", "-p", "$MOUNT/d1/d2/d3")
    im.w("/d1/d2/d3/f", 100)
    return im


def three_names(slug, **k):
    """LINK-002: three names in one folder."""
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/d")
    im.w("/d/a", 100)
    for n in ("bb", "ccc"):
        im.vm("ln", "$MOUNT/d/a", f"$MOUNT/d/{n}")
    return im


def extrefs(slug, **k):
    """LINK-006: names in an INODE_EXTREF item only, as those of the INODE_REF item are removed again."""
    im = image(slug, ["-n", "16384"], **k)
    im.vm("mkdir", "$MOUNT/d")
    names = [f"{n:03d}" + "x" * 252 for n in range(63)]
    im.w(f"/d/{names[0]}", 100)
    for n in names[1:]:
        im.vm("ln", f"$MOUNT/d/{names[0]}", f"$MOUNT/d/{n}")
    im.vm("rm", *[f"$MOUNT/d/{n}" for n in names[:61]])
    return im


def one(slug, **k):
    """INODE-001: a file, and one beside it."""
    im = image(slug, **k)
    im.w("/f", 5000)
    im.vm("chmod", "0640", "$MOUNT/f")
    im.w("/keep", 100)
    return im


def inline_full(slug, **k):
    """FILE-002: the largest inline file, the last item of the tree."""
    im = image(slug, mount=["max_inline=4095"], **k)
    im.w("/m", 4095, stream=1)
    return im


def small_first(slug, **k):
    """FILE-001: an inline file and one with an extent."""
    im = image(slug, **k)
    im.w("/s", 100)
    im.w("/big.bin", 65536)
    return im


def regular(slug, **k):
    """FILE-004: two files of one extent each."""
    im = image(slug, **k)
    im.w("/r", 131072)
    im.w("/f", 65536)
    return im


def gap(slug, **k):
    """FILE-010: data, a gap without an item, data."""
    im = image(slug, **k)
    im.w("/keep", 100)
    im.w("/f", ranges="0:65536,131072:65536")
    return im


def split(slug, **k):
    """FILE-011: the middle of an extent is written again."""
    im = image(slug, **k)
    im.w("/keep", 100)
    im.w("/f", 196608)
    im.sync()
    im.w("/f", ranges="65536:65536", version=2)
    return im


def hole(slug, **k):
    """FILE-009: a hole item between two data items."""
    im = image(slug, ["-O", "^no-holes"], **k)
    im.w("/keep", 100)
    im.w("/m", ranges="0:65536,131072:65536")
    return im


def prealloc_used(slug, **k):
    """FILE-004: a range that was never written, over the bytes of a removed file; no checksums, which would name it."""
    im = image(slug, **k)
    im.w("/keep", 100)
    for f, step in (("/old", lambda: im.w("/old", 65536)), ("/r", lambda: im.vm("fallocate", "-l", "65536", "$MOUNT/r"))):
        im.vm("touch", f"$MOUNT{f}")
        im.vm("chattr", "+C", f"$MOUNT{f}")
        step()
        im.sync()
        if f == "/old":
            im.vm("rm", "$MOUNT/old")
            im.sync()
            im.reopen()
    return im


def in_turn(slug, **k):
    """FILE-005: two files whose extents lie in turn."""
    im = image(slug, **k)
    for n in range(4):
        for f in ("/p", "/x"):
            im.w(f, ranges=f"{n * 65536}:65536")
            im.sync()
    return im


def prealloc(slug, **k):
    """FILE-007: a range that was never written, over old data."""
    im = image(slug, **k)
    im.w("/keep", 100)
    im.vm("fallocate", "-l", "16384", "$MOUNT/f")
    return im


def prealloc_over_stream(slug, **k):
    """COMP-002: a range that was never written, over the zlib stream of a removed file."""
    im = image(slug, mount=["compress-force=zlib"], **k)
    im.w("/keep", 100)
    half(im, "/old", 131072)
    im.sync()
    im.vm("rm", "$MOUNT/old")
    im.sync()
    im.reopen()
    im.vm("fallocate", "-l", "65536", "$MOUNT/f")
    return im


def lzo(slug, **k):
    im = image(slug, mount=["compress-force=lzo"], **k)
    half(im, "/f", 131072)
    im.sync()
    im.w("/h", 16384)
    im.w("/keep", 100)
    return im


def zlib_inline(slug, **k):
    im = image(slug, mount=["compress-force=zlib"], **k)
    im.w("/i", 4000)
    im.w("/keep", 100)
    return im


def snapshot(slug, **k):
    """SUBVOL-002: a subvolume, its snapshot, and a write after it."""
    im = image(slug, **k)
    im.w("/a", 100)
    im.vm("btrfs", "subvolume", "create", "$MOUNT/s")
    im.w("/s/f", 100)
    im.vm("btrfs", "subvolume", "snapshot", "$MOUNT/s", "$MOUNT/snap")
    im.w("/s/f", 200, version=2)
    return im


def two_subvolumes(slug, **k):
    """SUBVOL-005: two subvolumes, each with a file of the same name."""
    im = image(slug, **k)
    im.w("/a", 100)
    for n in "st":
        im.vm("btrfs", "subvolume", "create", f"$MOUNT/{n}")
        im.w(f"/{n}/f", 100)
    return im


def private(slug, **k):
    """SUBVOL-008: a subvolume whose top folder got another mode and owner after it was made."""
    im = image(slug, **k)
    im.w("/a", 100)
    im.vm("btrfs", "subvolume", "create", "$MOUNT/s")
    im.w("/s/f", 100)
    im.vm("chmod", "0700", "$MOUNT/s")
    im.vm("chown", "1001:2002", "$MOUNT/s")
    return im


def nested(slug, **k):
    """SUBVOL-005: a subvolume in a subvolume, each in a folder."""
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/a")
    im.vm("btrfs", "subvolume", "create", "$MOUNT/a/s1")
    im.vm("mkdir", "$MOUNT/a/s1/b")
    im.vm("btrfs", "subvolume", "create", "$MOUNT/a/s1/b/s2")
    im.w("/a/s1/b/s2/f", 100)
    return im


def link(slug, **k):
    im = image(slug, **k)
    im.w("/target", 100)
    im.vm("ln", "-s", "target", "$MOUNT/link")
    return im


def colored(slug, **k):
    im = image(slug, **k)
    im.w("/keep", 100)
    im.w("/u", 100)
    im.vm("setfattr", "-n", "user.color", "-v", "blue", "$MOUNT/u")
    return im


def acl(slug, **k):
    im = image(slug, **k)
    im.w("/f", 100)
    im.vm("chmod", "640", "$MOUNT/f")
    im.vm("setfacl", "-m", "u:1001:rw-,g:2002:r--", "$MOUNT/f")
    im.w("/keep", 100)
    return im


def long_attributes(slug, **k):
    im = image(slug, **k)
    im.w("/n", 100)
    im.vm("setfattr", "-n", "user." + "n" * 250, "-v", "ascii", "$MOUNT/n")
    im.vm("setfattr", "-n", "user." + "\u00e9" * 125, "-v", "utf8", "$MOUNT/n")
    return im


def verity(slug, **k):
    im = image(slug, ["-n", "16384"], **k)
    im.w("/v", 65536)
    im.sync()
    im.vm("$FSOP", "verity", "$MOUNT/v")
    im.w("/keep", 100)
    return im


BASES = {"DIR-006": small_text, "FILE-007 zlib": prealloc_over_stream, "SUBVOL-002 mode": private, "DIR-008 numbers": same_number, "FILE-007 used": prealloc_used, "SUBVOL-002 two": two_subvolumes, "DIR-008": long_name, "DIR-005": gone, "DIR-003": shared_hash, "LINK-001": deep, "LINK-002": three_names, "LINK-006": extrefs, "INODE-001": one, "FILE-002": inline_full,
         "FILE-001": small_first, "FILE-004": regular, "FILE-010": gap, "FILE-011": split, "FILE-009": hole, "FILE-005": in_turn, "FILE-007": prealloc, "COMP-002": lzo, "COMP-008": zlib_inline,
         "SUBVOL-002": snapshot, "SUBVOL-005": nested, "SYMLINK-001": link, "XATTR-001": colored, "XATTR-008": acl, "XATTR-006": long_attributes, "VERITY-001": verity}


def both(path, field, value):
    """A field of the two entries of a name."""
    return [(f"dir item of path {path}", field, value), (f"dir index of path {path}", field, value)]


def renamed(path, off, hexes):
    """Bytes of a name in its two entries and its reference."""
    return [*both(path, f"name@{30 + off}", hexes), (f"ref of path {path}", f"name@{10 + off}", hexes)]


def item(key, tree, value):
    """An item with other bytes, of any length; the leaf is packed again."""
    return f"replace {key} of {tree}", value, None


data = lambda at, n, path, start=None, **k: {"offset": at, "length": n, "kind": "content", "identity": path, **({"at": start} if start is not None else {}), **k}  # noqa: E731
zero = lambda at, n: {"offset": at, "length": n, "kind": "zero"}  # noqa: E731
SUMS = ("--data-sums", None, None)
APPLE, MANGO, LONGEST = "dir index of path /d/apple", "dir index of path /d/mango", f"dir index of path /d/{LONG}"

BREAKS = {
    ("DIR-001", 0): ("DIR-001", [("header of (*, 84, 0x5225aa39) of tree 5", "offset@9", "u64 0x5225aa3a")],
                     "Finds names by reading every item and never compares the hash: lists and opens apple as sound. Right: refused, as the leaf also holds the top folder."),
    ("DIR-002", 0): ("DIR-001", [(APPLE, "name_len@27", "u16 200")],
                     "Reads the name past the item: lists a name of 200 bytes, `apple` and what lies behind it in the leaf. Right: refused."),
    ("DIR-003", 0): ("DIR-008", [item("(258, 96, 2)", "tree 5", f"from {LONGEST} @0:27 u16 256 from {LONGEST} @29:256 a \"b\"")],
                     "Keeps the length in one byte and lists an entry without a name. The item is as long as the name says, so a test of the item's end does not find it. Right: refused."),
    ("DIR-004", 0): ("DIR-001", [item("(259, 96, 3)", "tree 5", f"from {APPLE} @0:27 u16 0 from {APPLE} @29:1")],
                     "Lists an entry without a name, whose path is the folder itself, and walks it again without end. The item ends with its header, so nothing else is wrong in it. Right: the listing of d ends with an error."),
    ("DIR-005", 1): ("DIR-005", [("header of (258, 84, 0xcc443fcc) of tree 5", "offset@9", "u64 0xd32c1e54"), *renamed("/d/a", 0, "2e")],
                     "Lists the stored name `.` as any other, so a file stands where a program means the folder itself. Right: only e and d are of use in d."),
    ("DIR-006", 0): ("DIR-001", both("/d/apple", "type@29", "u8 9"), "Lists apple as an object of a kind that there is not, or as a file. Right: refused."),
    ("DIR-007", 0): ("DIR-006", both("/d/apple", "type@29", "u8 7"), "Believes the entry, takes the file apple for a symlink and returns its bytes as the target. Right: an error for apple, the other names read."),
    ("DIR-008", 0): ("DIR-008 numbers", both("/s", "location.type@8", "u8 0"),
                     "Takes only the number out of the location: the subvolume s has the number of the folder d, and s shows the files of d. Right: s is listed and gives an error."),
    ("DIR-009", 0): ("DIR-005", both("/d/a", "location.objectid@0", "u64 260"),
                     "Takes the first item at or after the one it looks for, and shows a with the mode, time, size and bytes of e; or shows an empty file. Right: an error for a, as inode 260 is not there."),
    ("DIR-010", 0): ("DIR-006", [(APPLE, "name@34", "61")], "Lists appla from the index and opens it by the number beside it. Right: appla gives an error, as a search by name finds only apple."),
    ("DIR-011", 0): ("DIR-001", [item("(259, 96, 3)", "tree 5", f"from {APPLE} @0:35 from {MANGO} @0:34 71")],
                     "Reads on in the item as in a DIR_ITEM and lists a name mangq that nothing else knows. Right: Linux lists the first record of an index item only, so zebra, apple and mango."),
    ("DIR-012", 0): ("DIR-001", [("insert (259, 96, 1) of tree 5", f"from {APPLE} @0:34 71", None)],
                     "Lists the item of index 1, which stands for the entry `..`, and so a name applq that nothing else knows. Right: the listing begins at 2: zebra, apple and mango."),
    ("DIR-013", 0): ("DIR-001", [("inode of path /d", "size@16", "u64 0")], "Takes d for empty, as its size is 0. Right: zebra, apple and mango."),
    ("DIR-014", 0): ("DIR-003", renamed("/d/XM[HUXA@", 0, "4040404040404040"),
                     "Fails on the name that comes twice while it builds a table of names, and loses the folder. Right: Linux lists the name twice, and both open the first file."),
    ("DIR-015", 0): ("DIR-001", [("inode of path /d", "mode@52", "u32 33188"), *both("/d", "type@29", "u8 1")],
                     "Sees entries below d and lists it as a folder. Right: d is a file of 30 zero bytes.", {"content": {"/d": [zero(0, 30)]}}),
    ("DIR-016", 0): ("DIR-001", [("header of (262, 12, 259) of tree 5", "objectid@0", "u64 263")], "Never misses the inode of the reference and lists d as sound. Right: refused."),
    ("DIR-017", 0): ("DIR-001", [("insert (259, 96, 5) of tree 5", "", None)],
                     "Reads an entry's header at the place of an item without bytes, finds the item beside it there and lists mango twice, or fails outside the block. Right: zebra, apple and mango once, or an error."),
    ("DIR-018", 0): ("DIR-001", [("header of (259, 96, 4) of tree 5", "offset@9", "u64 0xFFFFFFFFFFFFFFFF"), ("ref of path /d/mango", "index@0", "u64 0xFFFFFFFFFFFFFFFF")],
                     "Goes on at the index plus 1, which is 0 again, and lists d without end. Right: the listing of d is an error."),

    ("LINK-001", 0): ("LINK-001", both("/d1/d2/d3/f", "location.objectid@0", "u64 258") + both("/d1/d2/d3/f", "type@29", "u8 2"),
                      "Walks d1/d2/d3/f/d2/d3/f and on without end. Right: f is a folder that gives an error, as it is d1 again."),
    ("LINK-002", 0): ("DIR-001", [("ref of path /d/zebra", "name@14", "62")], "Builds the path of an inode from its reference and calls the file zebrb. Right: zebra, as the entries say."),
    ("LINK-003", 0): ("LINK-002", [("inode of path /d/a", "nlink@40", "u32 1")], "Stops looking for names after the first, or takes bb and ccc for other files. Right: three names of one inode, whose count says 1."),
    ("LINK-004", 0): ("LINK-001", [("ref of path /d1/d2/d3/f", "name_len@8", "u16 200")], "Reads the name past the item and calls the file by 200 bytes of the leaf. Right: refused."),
    ("LINK-005", 0): ("LINK-006", [(f"extref of path /d/{EXTREFS[0]}", "name_len@16", "u16 256")], "Reads the name past the item, or into a buffer of 255 bytes. Right: refused."),
    ("LINK-006", 0): ("DIR-001", [("header of (262, 12, 259) of tree 5", "offset@9", "u64 999")], "Goes up from mango to a parent that is not there and loses the file or fails. Right: the entries lead to it."),

    ("INODE-001", 0): ("INODE-001", [("inode of path /f", "flags@64", "u64 0x1000")], "Does not know the flag and returns the bytes of f all the same. A gate. Right: refused."),
    ("INODE-002", 0): ("INODE-001", [item("(258, 1, 0)", "tree 5", "from inode of path /f @1:159")],
                       "Reads 160 bytes whatever the item's size is: each field of f is made of bytes of its neighbour, and the last byte is another item's. Right: refused."),
    ("INODE-003", 0): ("SYMLINK-001", [("inode of path /link", "mode@52", "u32 511")], "Takes a mode without a kind for a file's, and shows the link as a file whose data is its target. Right: refused."),
    ("INODE-004", 0): ("FILE-001", [("inode of path /s", "mode@52", "u32 4512"), *both("/s", "type@29", "u8 5")], "Reads the extents of any inode and returns 100 bytes for s. Right: a FIFO without data."),

    ("FILE-001", 0): ("FILE-002", [("inode of path /m", "size@16", "u64 4097"), ("inode of path /m", "nbytes@24", "u64 4097"),
                                   item("(258, 108, 0)", "tree 5", "from extent at 0 of path /m @0:8 u64 4097 from extent at 0 of path /m @16:4100 5a5a")],
                      "Returns the 4097 bytes that the item holds, or overruns a buffer of one sector. Right: Linux takes one sector from it, and the byte behind it is 0.",
                      {"content": {"/m": [data(0, 4095, "/m", stream=1), {"offset": 4095, "length": 1, "kind": "other", "what": "a byte of the longer item", "sha256": "bbeebd879e1dff6918546dc0c179fdde505f2a21591c9a9c96e36b054ec5af83"},
                                          zero(4096, 1)]}}),
    ("FILE-002", 0): ("FILE-001", [("extent at 0 of path /s", "ram_bytes@8", "u64 +100"), ("inode of path /s", "size@16", "u64 +100"), ("inode of path /s", "nbytes@24", "u64 +100")],
                      "Copies ram_bytes from the item, 100 bytes past its end, and returns another item's bytes in s. Right: refused."),
    ("FILE-003", 0): ("FILE-004", [item("(259, 108, 0)", "tree 5", "from extent at 0 of path /r @0:52")],
                      "Reads 53 bytes from an item of 52, the last one out of another item, and follows an address that is not the file's: f shows the bytes of r. Right: refused."),
    ("FILE-004", 0): ("FILE-007 used", [("extent at 0 of path /r", "type@20", "u8 3")],
                      "Takes a type that it does not know for a regular extent, and returns what a removed file left where r was never written. Right: refused."),
    ("FILE-005", 0): ("FILE-004", [("extent at 0 of path /r", "encryption@17", "u8 1")], "Does not look at the byte and returns what is stored as the file's data. A gate. Right: refused."),
    ("FILE-006", 0): ("FILE-010", [("header of (259, 108, 131072) of tree 5", "offset@9", "u64 131082")], "Lays the second extent at the key's byte, 10 behind its place, and returns shifted data. Right: refused."),
    ("FILE-007", 0): ("FILE-011", [("extent at 0 of path /f", "offset@37", "u64 10")], "Adds the offset as it is and returns f from its tenth byte on. Right: refused."),
    ("FILE-008", 0): ("FILE-009", [("extent at 65536 of path /m", "num_bytes@45", "u64 +4096"), ("extent at 65536 of path /m", "ram_bytes@8", "u64 +4096")],
                      "Writes the hole over the first sector of the data behind it, or puts that data 4096 bytes too late. Right: refused."),
    ("FILE-008", 1): ("FILE-009", [("extent at 65536 of path /m", "num_bytes@45", "u64 0xFFFFFFFFFFFFF000"), ("extent at 65536 of path /m", "ram_bytes@8", "u64 0xFFFFFFFFFFFFF000")],
                      "Adds the length to the key without looking for an overflow, so that the end lies before the item: a test for overlap passes, and the position goes back without end. Right: refused."),
    ("FILE-009", 0): ("FILE-005", [("extent at 65536 of path /p", "num_bytes@45", "u64 0")], "Puts each extent behind the one before, and all behind this one lies 64 KiB too early; or goes on by 0 bytes without end. Right: Linux steps over the item, and its range is zeros.",
                      {"content": {"/p": [data(0, 65536, "/p"), zero(65536, 65536), data(131072, 131072, "/p")]}}),
    ("FILE-010", 0): ("FILE-005", [("extent at 0 of path /p", "offset@37", "u64 4096")],
                      "Reads on past a buffer that is as long as the extent. Linux reads what the addresses say: p is 4096 bytes off, and its last sector there is the first one of x.",
                      {"content": {"/p": [data(0, 61440, "/p", 4096), data(61440, 4096, "/x", 0), data(65536, 196608, "/p")]}}),
    ("FILE-010", 1): ("COMP-001", [("extent at 0 of path /g", "offset@37", "u64 4096")], "Copies past the end of what the stream gives, foreign bytes of a buffer. Right: g from its second sector on, then zeros.",
                      {"content": {"/g": [r for n in range(3) for r in (data(4096 * n, 2048, "/g", 4096 * n + 4096, stream=1), zero(4096 * n + 2048, 2048))] + [zero(12288, 4096)]}}),
    ("FILE-011", 0): ("FILE-001", [("inode of path /s", "size@16", "u64 10000"), ("header of (258, 108, 0) of tree 5", "offset@9", "u64 4096")],
                      "Lays the inline bytes at the key's offset: zeros, then 100 bytes at 4096. Right: refused."),

    ("COMP-002", 0): ("FILE-007 zlib", [("extent at 0 of path /f", "compression@16", "u8 1")],
                      "Decompresses what lies there, the stream of a removed file, does not miss the checksums and returns that file's bytes. Right: an error for f, as Linux takes the range for a stream without checksums."),
    ("COMP-003", 0): ("COMP-002", [("bytes at 0 of path /f", "lzo total length@0", "u32 4096"), SUMS],
                      "Stops at the stream's own length and returns the first sectors, then zeros. Right: an error for f, as the length leaves most of the extent unused."),
    ("COMP-003", 1): ("COMP-002", [("bytes at 0 of path /f", "lzo segment length@4", "u32 6647"), SUMS],
                      "Goes to the next segment by a length that no segment of one sector has, over two others, and returns the fourth sector as the second. Right: an error for f."),
    ("COMP-004", 0): ("COMP-002", [("bytes at 0 of path /h", "lzo stream@0", "5c0000002800000012412000000000000000000000000000000000000000000000000000000000000000fd00001100002800000012422000000000000000000000000000000000000000000000000000000000000000fd0000110000"), SUMS],
                      "Lays each segment at its number times 4096 and mixes the two of 8192 bytes. Right: an error for h."),
    ("COMP-005", 0): ("COMP-001", [("bytes at 0 of path /g", "deflate block header@2", "07"), SUMS], "Hides the decoder's error and returns zeros. Right: an error for g."),
    ("COMP-005", 1): ("COMP-002", [("bytes at 0 of path /h", "lzo stream@0", "2d000000 18000000 1241 20 000000000000000000000000000000 ed 0000 110000 09000000 1242 20ff3c1f 110000"), SUMS],
                      "Decompresses all segments into one buffer, so that the match in the second one takes bytes of the first. Right: an error for h, as each segment stands for itself."),
    ("COMP-006", 0): ("COMP-001", [("extent at 0 of path /g", "disk_num_bytes@29", "u64 135168")], "Reads as much as the field says into a buffer of 128 KiB, or finds the stream's end early and returns g as sound. Right: an error for g."),
    ("COMP-007", 0): ("COMP-008", [("extent at 0 of path /i", "inline data: zlib stream@21", "789c7374a43d000002e91965")], "Fills the short output with zeros, as in an extent: 100 letters, then zeros. Right: an error for i."),

    ("SUBVOL-001", 0): ("SUBVOL-002", [item("(*, 251, *)", "tree 9", "from (*, 251, *) of tree 9 @1:7")], "Reads the UUID tree when it opens the volume and refuses it for the bad item. Right: a listing never needs the tree, and all is there."),
    ("SUBVOL-002", 0): ("SUBVOL-002", [item("(256, 132, 0)", "the root tree", "from root item of tree 256 @0:400")],
                        "Reads the fixed 439 bytes, the last 39 of another item, and shows s as sound with times that are none. Right: refused."),
    ("SUBVOL-003", 0): ("SUBVOL-002", [("(5, 156, 256) of the root tree", "name_len@16", "u16 200")], "Reads the name past the item and shows the subvolume under 200 bytes of the leaf. Right: refused."),
    ("SUBVOL-004", 0): ("SUBVOL-002", [("header of (256, 132, 0) of the root tree", "type@8", "u8 133")], "Fails for the whole folder, or crashes. Right: s is an empty folder, and all else reads."),
    ("SUBVOL-005", 0): ("SUBVOL-002", [("(256, 144, 5) of the root tree", "name@18", "74")], "Takes the name of a subvolume from its back reference and shows t. Right: s, with its file."),
    ("SUBVOL-005", 1): ("SUBVOL-002 two", [("(5, 156, 256) of the root tree", "name@18", "74")],
                        "Finds a subvolume by the name in the root references: that of s says t as well, and t shows the file of s. Right: t has its own file, and s is an empty folder."),
    ("SUBVOL-006", 0): ("SUBVOL-005", [("header of (256, 144, 5) of the root tree", "offset@9", "u64 257")], "Goes up by the back references for a path, from s1 to s2 to s1, without end. Right: a listing from the top reads all."),
    ("SUBVOL-006", 1): ("SUBVOL-005", [("dir item of path /b/s2 in 256", "location.objectid@0", "u64 256"), ("dir index of path /b/s2 in 256", "location.objectid@0", "u64 256"),
                                       ("header of (256, 156, 257) of the root tree", "offset@9", "u64 256")],
                        "Enters s1 again below itself, a/s1/b/s2/b/s2, without end. Right: an error for a/s1/b/s2."),
    ("SUBVOL-007", 0): ("SUBVOL-002", [("(6, 84, *) of the root tree", "location.objectid@0", "u64 999")], "Looks up the default subvolume first and does not open the volume. Right: a listing from the top level reads all."),
    ("SUBVOL-008", 0): ("SUBVOL-002 mode", [("header of (256, 1, 0) of tree 256", "type@8", "u8 2")], "Shows s by the inode that its root item holds, whose mode and owner are those of the day it was made. Right: an error for s."),
    ("SUBVOL-009", 0): ("SUBVOL-002", [("root item of tree 256", "flags@208", "u64 2")], "Does not know the flag and shows s as a common subvolume. A gate. Right: refused."),

    ("SYMLINK-001", 0): ("FILE-001", [("inode of path /big.bin", "mode@52", "u32 41471"), *both("/big.bin", "type@29", "u8 7")],
                         "Takes the bytes behind the header for the target and returns an address and lengths as text. Right: an error for the target."),
    ("SYMLINK-002", 0): ("SYMLINK-001", [("inode of path /link", "size@16", "u64 100")], "Returns 100 bytes as the target, the most of them from outside the item. Right: `target`.",
                         {"accepted": [{"text": '"path": "/link", "fact": "target_bytes", "view": 6, "dump": 100', "reason": "the size says 100, the item holds 6 bytes, and the driver fills up with NULs"}]}),
    ("XATTR-001", 0): ("XATTR-008", [("xattr system.posix_acl_access of path /f", "value@53", "u32 3")], "Reads the entries of a version that it does not know as permissions. Right: an error for the list, the file reads."),
    ("XATTR-002", 0): ("XATTR-001", [("xattr user.color of path /u", "data_len@25", "u16 +100")], "Returns `blue` and 100 bytes of the items behind it as the value. Right: refused."),
    ("XATTR-003", 0): ("XATTR-006", [(f"xattr user.{'n' * 250} of path /n", "name_len@27", "u16 256"), (f"xattr user.{'n' * 250} of path /n", "data_len@25", "u16 4"),
                                     ("header of (258, 24, 0x167a145d) of tree 5", "offset@9", "u64 0x7db6fc75")],
                       "Keeps the length in one byte and reads an empty name, or overruns a buffer of 255. Right: refused."),
    ("VERITY-001", 0): ("VERITY-001", [("(258, 36, 0) of tree 5", "size@0", "u64 512")], "Never looks at the descriptor and returns v, or reads 512 bytes where 256 are stored. Right: v does not open."),
}
