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


def shared_hash(slug, **k):
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/d")
    for n in SHARED:
        im.w(f"/d/{n}", 100)
    return im


def deep(slug, **k):
    """BTRFS-VAL-LINK-001: a file three folders down."""
    im = image(slug, **k)
    im.vm("mkdir", "-p", "$MOUNT/d1/d2/d3")
    im.w("/d1/d2/d3/f", 100)
    return im


def extrefs(slug, **k):
    """BTRFS-VAL-LINK-006: names in an INODE_EXTREF item only, as those of the INODE_REF item are removed again."""
    im = image(slug, ["-n", "16384"], **k)
    im.vm("mkdir", "$MOUNT/d")
    names = [f"{n:03d}" + "x" * 252 for n in range(63)]
    im.w(f"/d/{names[0]}", 100)
    for n in names[1:]:
        im.vm("ln", f"$MOUNT/d/{names[0]}", f"$MOUNT/d/{n}")
    im.vm("rm", *[f"$MOUNT/d/{n}" for n in names[:61]])
    return im


def one(slug, **k):
    """BTRFS-VAL-INODE-001: a file, and one beside it."""
    im = image(slug, **k)
    im.w("/f", 5000)
    im.vm("chmod", "0640", "$MOUNT/f")
    im.w("/keep", 100)
    return im


def inline_full(slug, **k):
    """BTRFS-VAL-EXTENT-002: the largest inline file, the last item of the tree."""
    im = image(slug, mount=["max_inline=4095"], **k)
    im.w("/m", 4095, stream=1)
    return im


def small_first(slug, **k):
    """BTRFS-VAL-EXTENT-001: an inline file and one with an extent."""
    im = image(slug, **k)
    im.w("/s", 100)
    im.w("/big.bin", 65536)
    return im


def regular(slug, **k):
    """BTRFS-VAL-EXTENT-004: two files of one extent each."""
    im = image(slug, **k)
    im.w("/r", 131072)
    im.w("/f", 65536)
    return im


def hole(slug, **k):
    """BTRFS-VAL-EXTENT-009: a hole item between two data items."""
    im = image(slug, ["-O", "^no-holes"], **k)
    im.w("/keep", 100)
    im.w("/m", ranges="0:65536,131072:65536")
    return im


def prealloc_used(slug, **k):
    """BTRFS-VAL-EXTENT-004: a range that was never written, over the bytes of a removed file; no checksums, which would name it."""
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
    """BTRFS-VAL-EXTENT-005: two files whose extents lie in turn."""
    im = image(slug, **k)
    for n in range(4):
        for f in ("/p", "/x"):
            im.w(f, ranges=f"{n * 65536}:65536")
            im.sync()
    return im


def lzo(slug, **k):
    im = image(slug, mount=["compress-force=lzo"], **k)
    half(im, "/f", 131072)
    im.sync()
    im.w("/h", 16384)
    im.w("/keep", 100)
    return im


def snapshot(slug, **k):
    """BTRFS-VAL-SUBVOL-002: a subvolume, its snapshot, and a write after it."""
    im = image(slug, **k)
    im.w("/a", 100)
    im.vm("btrfs", "subvolume", "create", "$MOUNT/s")
    im.w("/s/f", 100)
    im.vm("btrfs", "subvolume", "snapshot", "$MOUNT/s", "$MOUNT/snap")
    im.w("/s/f", 200, version=2)
    return im


def nested(slug, **k):
    """BTRFS-VAL-SUBVOL-005: a subvolume in a subvolume, each in a folder."""
    im = image(slug, **k)
    im.vm("mkdir", "$MOUNT/a")
    im.vm("btrfs", "subvolume", "create", "$MOUNT/a/s1")
    im.vm("mkdir", "$MOUNT/a/s1/b")
    im.vm("btrfs", "subvolume", "create", "$MOUNT/a/s1/b/s2")
    im.w("/a/s1/b/s2/f", 100)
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


def dot_dot(slug, **k):
    """A folder of three empty files, beside one file."""
    im = image(slug, **k)
    im.w("/keep", 100)
    im.vm("mkdir", "$MOUNT/d")
    for n in ("zebra", "ab", "mango"):
        im.vm("touch", f"$MOUNT/d/{n}")
    return im


def symlink(slug, **k):
    """BTRFS-VAL-SYMLINK-001: a link to a file beside it."""
    im = image(slug, **k)
    im.w("/target", 100)
    im.vm("ln", "-s", "target", "$MOUNT/link")
    return im


THREE = f"xattr user.{'€' * 83}n of path /n"
LINK = "/".join(f"d{k:03}" for k in range(599)) + "/f.txt"


def three_bytes(slug, **k):
    """An attribute name of 255 bytes, 83 characters of three bytes among them, and one of characters of two."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/n", 100)
    im.vm("setfattr", "-n", f"user.{'€' * 83}n", "-v", "ascii", "$MOUNT/n")
    im.vm("setfattr", "-n", f"user.{'é' * 125}", "-v", "utf8", "$MOUNT/n")
    return im


def long_target(slug, **k):
    """An inline file and one of 3000 bytes in an extent."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/s", 100)
    im.w("/big.bin", 3000)
    return im


BASES = {"fresh XATTR-012": three_bytes, "fresh SYMLINK-007": long_target, "BTRFS-VAL-SYMLINK-001": symlink, "fresh DIR-020": dot_dot, "BTRFS-VAL-EXTENT-007 used": prealloc_used, "BTRFS-VAL-DIR-008": long_name, "BTRFS-VAL-DIR-003": shared_hash, "BTRFS-VAL-LINK-001": deep, "BTRFS-VAL-LINK-006": extrefs,
         "BTRFS-VAL-INODE-001": one, "BTRFS-VAL-EXTENT-002": inline_full, "BTRFS-VAL-EXTENT-001": small_first, "BTRFS-VAL-EXTENT-009": hole, "BTRFS-VAL-EXTENT-005": in_turn,
         "BTRFS-VAL-COMPRESS-002": lzo, "BTRFS-VAL-SUBVOL-002": snapshot, "BTRFS-VAL-SUBVOL-005": nested, "BTRFS-VAL-XATTR-001": colored, "BTRFS-VAL-XATTR-008": acl,
         "BTRFS-VAL-XATTR-006": long_attributes, "BTRFS-VAL-VERITY-001": verity}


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
APPLE, LONGEST = "dir index of path /d/apple", f"dir index of path /d/{LONG}"

BREAKS = {
    "BTRFS-CHK-DIR-013": ("BTRFS-VAL-DIR-001", [("header of (*, 84, 0x5225aa39) of tree 5", "offset@9", "u64 0x5225aa3a")],
                     "Finds names by reading every item and never compares the hash: lists and opens apple as sound. Right: refused, as the leaf also holds the top folder."),
    "BTRFS-CHK-DIR-016": ("BTRFS-VAL-DIR-001", both("/d/apple", "type@29", "u8 9"), "Lists apple as an object of a kind that there is not, or as a file. Right: refused."),
    "BTRFS-DMG-DIR-017": ("BTRFS-VAL-DIR-003", renamed("/d/XM[HUXA@", 0, "4040404040404040"),
                     "Fails on the name that comes twice while it builds a table of names, and loses the folder. Right: Linux lists the name twice, and both open the first file."),

    "BTRFS-GRD-DIR-020": ("fresh DIR-020", [("dir index of path /d/ab", "name@30", "a \"..\""), ("ref of path /d/ab", "name@10", "a \"..\""),
                      ("insert (259, 84, 447303723) of tree 5", "from dir item of path /d/ab @0:30 a \"..\"", None), ("delete (259, 84, 251612862) of tree 5", None, None)],
                     "Takes the entry .. of d for the parent folder: a path through it leads up out of d, or the entry is dropped. Right: the volume is read as valid; the file named .. is stored and not reachable by that name.",
                     {"content": {"/d/ab": None}}),

    "BTRFS-CHK-INODE-016": ("BTRFS-VAL-INODE-001", [("inode of path /f", "flags@64", "u64 0x1000")], "Does not know the flag and returns the bytes of f all the same. A gate. Right: refused."),
    "BTRFS-DMG-INODE-018": ("BTRFS-VAL-EXTENT-001", [("inode of path /s", "mode@52", "u32 4512"), *both("/s", "type@29", "u8 5")], "Reads the extents of any inode and returns 100 bytes for s. Right: a FIFO without data."),

    "BTRFS-CHK-INODE-019": ("BTRFS-VAL-SYMLINK-001", [("inode of path /link", "mode@52", "u32 511")], "Takes a mode without a kind for a file's, and shows the link as a file whose data is its target. Right: refused."),

    "BTRFS-DMG-EXTENT-015": ("BTRFS-VAL-EXTENT-002", [("inode of path /m", "size@16", "u64 4097"), ("inode of path /m", "nbytes@24", "u64 4097"),
                                   item("(258, 108, 0)", "tree 5", "from extent at 0 of path /m @0:8 u64 4097 from extent at 0 of path /m @16:4100 5a5a")],
                      "Returns the 4097 bytes that the item holds, or overruns a buffer of one sector. Right: Linux takes one sector from it, and the byte behind it is 0.",
                      {"content": {"/m": [data(0, 4095, "/m", stream=1), {"offset": 4095, "length": 1, "kind": "other", "what": "a byte of the longer item", "sha256": "bbeebd879e1dff6918546dc0c179fdde505f2a21591c9a9c96e36b054ec5af83"},
                                          zero(4096, 1)]}}),
    "BTRFS-CHK-EXTENT-017": ("BTRFS-VAL-EXTENT-007 used", [("extent at 0 of path /r", "type@20", "u8 3")],
                      "Takes a type that it does not know for a regular extent, and returns what a removed file left where r was never written. Right: refused."),

    "BTRFS-DMG-COMPRESS-014": ("BTRFS-VAL-COMPRESS-002", [("bytes at 0 of path /h", "lzo stream@0", "5c0000002800000012412000000000000000000000000000000000000000000000000000000000000000fd00001100002800000012422000000000000000000000000000000000000000000000000000000000000000fd0000110000"), SUMS],
                      "Lays each segment at its number times 4096 and mixes the two of 8192 bytes. Right: an error for h."),

    "BTRFS-CHK-SUBVOL-024": ("BTRFS-VAL-SUBVOL-002", [("root item of tree 256", "flags@208", "u64 2")], "Does not know the flag and shows s as a common subvolume. A gate. Right: refused."),

    "BTRFS-DMG-SYMLINK-007": ("fresh SYMLINK-007", [("bytes at 0 of path /big.bin", "data@0", LINK.encode().hex(), "inode of path /big.bin", "mode@52", "u32 41471", "dir item of path /big.bin", "type@29", "u8 7", "dir index of path /big.bin", "type@29", "u8 7", "--data-sums")],
        "Takes the bytes behind the header for the target and returns an address and lengths as text. Right: an error for the target."),
    "BTRFS-CHK-XATTR-010": ("BTRFS-VAL-XATTR-008", [("xattr system.posix_acl_access of path /f", "value@53", "u32 3")], "Reads the entries of a version that it does not know as permissions. Right: an error for the list, the file reads."),
    "BTRFS-CHK-XATTR-013": ("BTRFS-VAL-XATTR-008", [("xattr system.posix_acl_access of path /f", "value@57", "u16 64")], "Takes the entry of unknown tag 64 for a known type or skips it, and returns an ACL of /f without its owner entry or with an invented one. Right: an error for the list (EINVAL), the file reads."),
    "BTRFS-DMG-XATTR-012": ("fresh XATTR-012", [(THREE, "name_len@27", "u16 257", THREE, "data_len@25", "u16 3", THREE, "name@284", "e282ac", "header of (258, 24, 0x72bade2) of tree 5", "offset@9", "u64 0x5f5f4cb2")],
        "Keeps the length in one byte and reads a name of one byte, or overruns a buffer of 255. Right: refused."),
}
