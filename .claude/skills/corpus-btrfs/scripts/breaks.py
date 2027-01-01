"""The broken images, one for each case of a broken form that has an edit. BASES makes the sound volume that the edit is made on, by the ID of the catalog's case that has its form; BREAKS gives the
edits, in btrfsedit.py's words, and what the image shows: {case: (base, [(STRUCTURE, FIELD@OFFSET, VALUE)...], shows)}. Images of one base share it (the design's seed). Imported by
make-designs.py."""
from cases_volumes import simple_files
from designlib import Image


def files(slug, **k):
    """BTRFS-VAL-CSUM-001: a regular file and an inline one."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/data.bin", 65536)
    im.w("/small.txt", 100)
    return im


def many(slug, **k):
    """BTRFS-VAL-TREE-001: a file tree of two levels."""
    im = Image(slug, size="128M", plain=True, **k)
    im.vm("$FSOP", "fill", "$MOUNT/d", "--count", 200, "--seed", "$SEED", "--identity-root", "/d")
    return im


def names(slug, **k):
    """BTRFS-VAL-DIR-001: a folder of three files, and a file beside it."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/keep", 100)
    im.vm("mkdir", "$MOUNT/d")
    for n in ("zebra", "apple", "mango"):
        im.vm("touch", f"$MOUNT/d/{n}")
    return im


def zlib(slug, **k):
    """BTRFS-VAL-COMPRESS-001: two compressed extents."""
    from cases_files import half
    im = Image(slug, size="128M", plain=True, mount=["compress-force=zlib"], **k)
    half(im, "/f", 131072)
    im.sync()
    half(im, "/g", 16384)
    im.w("/plain", 100)
    return im


def raid0(slug, **k):
    """BTRFS-VAL-RAID-003: data and metadata striped over two devices."""
    im = Image(slug, ["-m", "raid0", "-d", "raid0"], others=["256M"], plain=True, **k)
    simple_files(im)
    return im


BASES = {"BTRFS-VAL-CSUM-001": files, "BTRFS-VAL-TREE-001": many, "BTRFS-VAL-DIR-001": names, "BTRFS-VAL-COMPRESS-001": zlib, "BTRFS-VAL-RAID-003": raid0}

BREAKS = {
    "BTRFS-CHK-CSUM-012": ("BTRFS-VAL-CSUM-001", [("root block of tree 5", "csum@0", "flip", "--stale", "root block of tree 5")],
        "Leaves the block out and shows an empty root as sound. Right: the volume does not open, or everything reads."),
}

# what a break breaks besides its own case's rule, in any of the three files: the check's names
ALSO = {
    "BTRFS-CHK-CSUM-010": ("BTRFS-DMG-CSUM-011",),
    "BTRFS-CHK-DIR-016": ("entry-type-not-inode",),
    "BTRFS-CHK-INODE-019": ("entry-type-not-inode",),
    "BTRFS-DMG-CSUM-011": ("BTRFS-CHK-CSUM-010",),
}
