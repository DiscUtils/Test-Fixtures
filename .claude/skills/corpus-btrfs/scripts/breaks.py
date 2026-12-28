"""The broken images: BASES makes the sound volume that a rule is broken on, by the ID of the catalog's case that has its form; BREAKS gives the edits, in btrfsedit.py's words, and what the
image shows. {(rule without BTRFS-INV-, number of its break): (base, [(STRUCTURE, FIELD@OFFSET, VALUE)...], shows)}. Images of one base share it (the design's seed). Imported by make-designs.py."""
from cases_volumes import simple_files
from designlib import Image


def files(slug, **k):
    """CSUM-001: a regular file and an inline one."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/data.bin", 65536)
    im.w("/small.txt", 100)
    return im


def rewritten(slug, **k):
    """CSUM-001: the same, and the inline one is written again in a transaction of its own."""
    im = files(slug, **k)
    im.sync()
    im.w("/small.txt", 100, version=2)
    return im


def many(slug, **k):
    """TREE-001: a file tree of two levels."""
    im = Image(slug, size="128M", plain=True, **k)
    im.vm("$FSOP", "fill", "$MOUNT/d", "--count", 200, "--seed", "$SEED", "--identity-root", "/d")
    return im


def names(slug, **k):
    """DIR-001: a folder of three files, and a file beside it."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/keep", 100)
    im.vm("mkdir", "$MOUNT/d")
    for n in ("zebra", "apple", "mango"):
        im.vm("touch", f"$MOUNT/d/{n}")
    return im


def zlib(slug, **k):
    """COMP-001: two compressed extents."""
    from cases_files import half
    im = Image(slug, size="128M", plain=True, mount=["compress-force=zlib"], **k)
    half(im, "/f", 131072)
    im.sync()
    half(im, "/g", 16384)
    im.w("/plain", 100)
    return im


def raid0(slug, **k):
    """RAID-003: data and metadata striped over two devices."""
    im = Image(slug, ["-m", "raid0", "-d", "raid0"], others=["256M"], plain=True, **k)
    simple_files(im)
    return im


BASES = {"CSUM-001": files, "CSUM-001 again": rewritten, "TREE-001": many, "DIR-001": names, "COMP-001": zlib, "RAID-003": raid0}

BREAKS = {
    ("CSUM-002", 0): ("CSUM-001", [("extent at 0 of path /small.txt", "inline data@21", "flip"), ("--stale", "root block of tree 5", None)],
                      "Reads the block all the same and returns a changed byte of small.txt, which lies in it. Right: the tree's root fails its checksum in both copies, and the volume does not open."),
    ("CHUNK-001", 0): ("RAID-003", [("chunk of data", "num_stripes@44", "u16 0")],
                       "Divides by the number of stripes, or maps the chunk nowhere. Right: the item is refused, and the volume with it."),
    ("COMP-001", 0): ("COMP-001", [("extent at 0 of path /g", "compression@16", "u8 4")],
                      "Takes an algorithm that it does not know for none and returns the stream. Right: the item is refused, and with its leaf the volume."),
    ("CSUM-001", 1): ("COMP-001", [("bytes at 0 of path /f", "data@0", "from bytes at 0 of path /g @0:12288")],
                      "Decompresses what lies there, a sound stream of g, and returns the bytes of g in f. Right: an error for f, whose first stored sectors fail their checksums; g and plain read."),
    ("TREE-001", 0): ("TREE-001", [("block 1 of level 0 of tree 5", "level@100", "u8 1")],
                      "Reads the leaf's items as pointers and follows them. Right: an error for what lies in the leaf; the volume opens."),
    ("DIR-005", 0): ("DIR-001", [("header of (*, 84, 0x5225aa39) of tree 5", "offset@9", "u64 0x99d5c4a4"), ("dir item of path /d/apple", "name@33", "2f"), ("dir index of path /d/apple", "name@33", "2f"),
                                 ("ref of path /d/apple", "name@13", "2f")],
                     "Returns the name `app/e`, which leads into another path. Right: the listing ends with an error at this entry."),
    ("SB-009", 0): ("CSUM-001 again", [("super", "bytenr@48", "u64 67108864"), ("super", "generation@72", "from backup root -1 @8:8"), ("super", "root@80", "from backup root -1 @0:8"),
                                      ("super", "root_level@198", "from backup root -1 @152:1")],
                    "Does not compare the field, takes a copy that is one transaction old for the primary and returns the bytes that small.txt had before. Right: refused."),
}
