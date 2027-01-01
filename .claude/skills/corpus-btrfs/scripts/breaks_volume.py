"""The broken images of the volume's own structures: super block, chunks, devices, trees, checksums, log. BASES and BREAKS as in breaks.py; a base of a name that breaks.py has stands there.
Imported by make-designs.py."""
from cases_volumes import simple_files
from designlib import Image


def moved(slug, **k):
    """BTRFS-VAL-CHUNK-001: the system chunk lies where its logical and its physical address differ."""
    im = Image(slug, plain=True, **k)
    im.vm("btrfs", "balance", "start", "-f", "-s", "$MOUNT")
    simple_files(im)
    return im


def unsummed(writer, *options, others=()):
    """The files of a base without checksums for their data, so that nothing holds a careless reader back from other bytes."""
    def base(slug, **k):
        im = Image(slug, list(options), others=list(others), plain=True, mount=["nodatasum"], **k)
        if writer:
            im.vm("btrfs", "balance", "start", "-f", "-s", "$MOUNT")
        simple_files(im)
        return im
    return base


def raid5(slug, **k):
    """BTRFS-VAL-RAID-009: data and metadata with one parity over three devices."""
    im = Image(slug, ["-m", "raid5", "-d", "raid5"], others=["256M"] * 2, plain=True, **k)
    simple_files(im)
    return im


def raid1c3(slug, **k):
    """BTRFS-VAL-RAID-007 on three devices: each chunk has three stripes, all copies."""
    im = Image(slug, ["-m", "raid1c3", "-d", "raid1c3"], others=["256M"] * 2, plain=True, **k)
    simple_files(im)
    return im


def old_cache(slug, **k):
    """BTRFS-VAL-SUPER-005 without a free space tree: the bytes behind the label, cache_generation, are not zero."""
    im = Image(slug, ["-O", "^free-space-tree,^block-group-tree"], size="128M", plain=True, **k)
    im.w("/a.txt", 100)
    return im


def three_trees(slug, **k):
    """A subvolume of a few leaves and two snapshots of it; then one file of `a` and the same one of `b` change in one commit. The leaf of that file is there three times, with one first key: in
    `a` and `b` of one generation, in `old` of an earlier one."""
    im = Image(slug, size="128M", plain=True, **k)
    im.vm("btrfs", "subvolume", "create", "$MOUNT/a")
    im.vm("$FSOP", "fill", "$MOUNT/a", "--count", 40, "--size", 1000, "--seed", "$SEED", "--identity-root", "/a")
    im.sync()
    for s in ("old", "b"):
        im.vm("btrfs", "subvolume", "snapshot", "$MOUNT/a", f"$MOUNT/{s}")
    im.sync()
    im.w("/a/f20", ranges="0:1000", version=2)            # into the same inode
    im.w("/b/f20", ranges="0:1000")
    im.sync()
    return im


def logged_folder(slug, **k):
    """BTRFS-VAL-LOG-017: a folder of nine files; two deleted and one made, the folder synced alone."""
    im = Image(slug, size="128M", plain=True, **k)
    im.vm("mkdir", "$MOUNT/d")
    for n in range(1, 10):
        im.vm("touch", f"$MOUNT/d/f{n:02d}")
    im.sync()
    im.vm("rm", "$MOUNT/d/f03")
    im.vm("rm", "$MOUNT/d/f07")
    im.vm("touch", "$MOUNT/d/g")
    im.fsync("/d")
    im.crash()
    return im


BASES = {"BTRFS-VAL-CHUNK-001 nosum": unsummed(True), "BTRFS-VAL-CHUNK-001": moved, "BTRFS-VAL-RAID-009": raid5, "BTRFS-VAL-RAID-007": raid1c3, "BTRFS-VAL-SUPER-005": old_cache, "three trees": three_trees,
         "BTRFS-VAL-LOG-017": logged_folder}

CHUNK, SUMS = "chunk of data", "header of (-10, 128, *) of tree 7"
LEAF = "block {} of level 0 of tree 256"
LEAF_AT = 2                                                    # which leaf of the three trees holds f20
BREAKS = {
    # ---- chunks
    "BTRFS-CHK-CHUNK-013": ("BTRFS-VAL-CHUNK-001", [(CHUNK, "type@24", "u64 0x100000001")],
                       "Gate. Ignores the type bit that it does not know and lists the files. Right: refused."),
    # ---- checksums
    "BTRFS-CHK-CSUM-010": ("BTRFS-VAL-CSUM-001", [("sum at 0 of path /data.bin", "csum@0", "flip")],
        "Gives up the whole file or the volume over one bad sector. Right: an error for the first 4 KiB of data.bin alone, or its bytes from a reader that says so."),
    "BTRFS-DMG-CSUM-011": ("BTRFS-VAL-RAID-009", [("bytes at 0 of path /big", "data@0", "5a x 4096"), ("parity P of 154271744", "data@0", "a5 x 65536")],
                      "Rebuilds the bad sector from the parity and returns it without a second look: garbage. Right: an error for the first 4 KiB of big, the rest reads."),
    "BTRFS-DMG-CSUM-014": ("BTRFS-VAL-CSUM-001", [("insert (-13, 248, 1) of the root tree", "", "super", "flags@56", "u64 +0x8000000000", "super copy 1", "flags@56", "u64 +0x8000000000")],
        "Takes the checksums for those of the new type and gives an error for every file. Right: refused, or every file as written."),
    # ---- super block
    "BTRFS-CHK-SUPER-012": ("BTRFS-VAL-CSUM-001", [("super", "magic@64", "0000000000000000")],
                    "Does not test the magic, or turns to the copy at 64 MiB, and lists the files. Right: no Btrfs volume."),
    "BTRFS-CHK-SUPER-013": ("BTRFS-VAL-CSUM-001", [("super", "csum@0", "flip", "--stale", "super")],
        "Opens an empty volume or crashes. Right: refused, or every file as written."),
    "BTRFS-CHK-SUPER-014": ("BTRFS-VAL-CSUM-001", [("super", "incompat_flags@188", "u64 +0x4000000000000000")],
                    "Gate. Ignores an incompatible feature that it does not know and lists the files. Right: refused."),
    "BTRFS-CHK-CSUM-015": ("BTRFS-VAL-CSUM-001", [("super", "csum_type@196", "u16 4")],
                    "Gate. Falls back to CRC-32C, which fits here, and lists the files. Right: refused."),
    "BTRFS-DMG-SUPER-017": ("BTRFS-VAL-SUPER-005", [("super", "label@299", "4c x 256")],
                    "Looks for the end of the label behind its field: 256 letters L and bytes of the next field. Right: refused, as Linux does.",
                    {"kernel_warnings_expected": True}),
    # ---- tree blocks
    "BTRFS-DMG-TREE-012": ("three trees", [(LEAF, "items and header@56", "from block {} of level 0 of tree 257 @56:16328")],
                      "Does not compare the generation: a/f20 has the bytes that it had before the last change. Right: an error for what lies in the leaf."),
    "BTRFS-DMG-TREE-013": ("three trees", [(LEAF, "fsid@32", "a5 x 16"), (LEAF, "items and header@56", "from block {} of level 0 of tree 258 @56:16328")],
                      "Takes a block that another file system left: a/f20 has other bytes. Right: an error for what lies in the leaf."),
    # ---- layouts
    "BTRFS-VAL-RAID-022": ("BTRFS-VAL-RAID-007", [(CHUNK, "type@24", "u64 0x41"), (CHUNK, "sub_stripes@46", "u16 2"), ("block group of data", "flags@16", "u64 0x41")],
                      "Makes two pairs of three stripes: the second 64 KiB of big come from the third device. Right: one pair, and a stripe that nothing uses: big reads whole."),
    # ---- the log
}
for k in ("BTRFS-DMG-TREE-012", "BTRFS-DMG-TREE-013"):          # the leaf that holds a/f20
    base, edits, shows = BREAKS[k]
    BREAKS[k] = base, [tuple(w.format(LEAF_AT) for w in e) for e in edits], shows
