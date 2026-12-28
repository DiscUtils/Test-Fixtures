"""The broken images of the volume's own structures: super block, chunks, devices, trees, checksums, accounting, log. BASES and BREAKS as in breaks.py; a base of a name that breaks.py has
stands there. Imported by make-designs.py."""
from cases_volumes import simple_files
from designlib import Image


def moved(slug, **k):
    """CHUNK-001: the system chunk lies where its logical and its physical address differ."""
    im = Image(slug, plain=True, **k)
    im.vm("btrfs", "balance", "start", "-f", "-s", "$MOUNT")
    simple_files(im)
    return im


def raid10(slug, **k):
    """RAID-008: data and metadata on two pairs of devices."""
    im = Image(slug, ["-m", "raid10", "-d", "raid10"], others=["256M"] * 3, plain=True, **k)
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


def two_inline(slug, **k):
    """TREE-009: two inline files of one length."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/a.txt", 100)
    im.w("/b.txt", 100)
    return im


def raid1c3(slug, **k):
    """RAID-007 on three devices: each chunk has three stripes, all copies."""
    im = Image(slug, ["-m", "raid1c3", "-d", "raid1c3"], others=["256M"] * 2, plain=True, **k)
    simple_files(im)
    return im


def raid5(slug, **k):
    """RAID-010: data and metadata with one parity over three devices."""
    im = Image(slug, ["-m", "raid5", "-d", "raid5"], others=["256M"] * 2, plain=True, **k)
    simple_files(im)
    return im


def two_states(slug, **k):
    """SB-001: the commit before the last one has a.txt, the last one b.txt."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/a.txt", 100)
    im.sync()
    im.vm("rm", "$MOUNT/a.txt")
    im.w("/b.txt", 100)
    im.sync()
    return im


def old_cache(slug, **k):
    """SB-005 without a free space tree: the bytes behind the label, cache_generation, are not zero."""
    im = Image(slug, ["-O", "^free-space-tree,^block-group-tree"], size="128M", plain=True, **k)
    im.w("/a.txt", 100)
    return im


def two_sums(slug, **k):
    """A preallocated file with two written places: two checksum items in one leaf."""
    im = Image(slug, size="128M", plain=True, **k)
    im.vm("fallocate", "-l", 1048576, "$MOUNT/part.bin")
    im.w("/part.bin", ranges="262144:8192")
    im.w("/part.bin", ranges="786432:4096")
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


def three_names(slug, **k):
    """LINK-002: one inode of three names in one folder."""
    im = Image(slug, size="128M", plain=True, **k)
    im.vm("mkdir", "$MOUNT/d")
    im.w("/d/a", 5)
    im.vm("ln", "$MOUNT/d/a", "$MOUNT/d/bb")
    im.vm("ln", "$MOUNT/d/a", "$MOUNT/d/ccc")
    return im


def long_folder(slug, **k):
    """TREE-005, second route: a folder whose index items fill several leaves."""
    im = Image(slug, size="128M", plain=True, **k)
    im.vm("$FSOP", "fill", "$MOUNT/d", "--count", 400, "--name-len", 200, "--seed", "$SEED", "--identity-root", "/d")
    return im


def quota(slug, **k):
    """SPACE-004: full quotas with sound counts."""
    im = Image(slug, plain=True, **k)
    im.vm("btrfs", "subvolume", "create", "$MOUNT/s1")
    im.w("/s1/f", 65536)
    im.vm("btrfs", "quota", "enable", "$MOUNT")
    im.vm("btrfs", "quota", "rescan", "-w", "$MOUNT")
    im.w("/s1/g", 65536)
    im.sync()
    return im


def v1_cache(slug, **k):
    """SPACE-003: a data block group large enough for a cache of the first version, with free ranges between files."""
    im = Image(slug, ["-O", "^block-group-tree,^free-space-tree"], size="1G", plain=True, **k)
    for n in range(20):
        im.w(f"/f{n:02d}", 1 << 20)
        im.sync()
    for n in range(1, 20, 2):
        im.vm("rm", f"$MOUNT/f{n:02d}")
    im.sync()
    return im


def raid0_plain(slug, **k):
    """Metadata striped over two devices, block groups in the extent tree, no free space records."""
    im = Image(slug, ["-m", "raid0", "-d", "raid0", "-O", "^free-space-tree,^block-group-tree"], others=["256M"], plain=True, mount=["nospace_cache"], **k)
    simple_files(im)
    return im


def logged_file(slug, **k):
    """LOG-001: one file that only the log has."""
    im = Image(slug, size="128M", plain=True, **k)
    im.w("/old", 100)
    im.sync()
    im.w("/new", 65536)
    im.fsync("/new")
    im.crash()
    return im


def logged_folder(slug, **k):
    """LOG-017: a folder of nine files; two deleted and one made, the folder synced alone."""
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


def sprout(slug, **k):
    """DEV-011: a seed device and the device that was added to it. The two disks change places at the end, so that the first one is the sprout, which a mount of the first shows."""
    im = Image(slug, spare=["256M"], plain=True, **k)
    simple_files(im)
    im.close()
    im.vm("btrfstune", "-f", "-S", 1, "$DEV")
    im.open()
    im.vm("btrfs", "device", "add", "-f", "$DEV1", "$MOUNT")
    im.remount("rw")
    im.w("/new", 100)
    im.close()
    im.vm("$OPS", "swap-disks", "$DEV", "$DEV1")
    im.open(scan=["$DEV1"])
    return im


def replacing(slug, **k):
    """DEV-016: a replace of the first device, stopped by a power cut while it copies."""
    im = Image(slug, ["-m", "raid1", "-d", "raid0"], others=["256M"], spare=["256M"], plain=True, **k)
    simple_files(im)
    im.w("/large", 32 << 20)
    im.sync()
    im.vm("$OPS", "throttle", 1, 1 << 20)
    im.vm("btrfs", "replace", "start", "-f", 1, "$DEV2", "$MOUNT")
    im.vm("sleep", 2)                                          # the start commits; a commit here could wait for the copy to end
    im.crash()
    return im


BASES = {"CHUNK-001 nosum": unsummed(True), "RAID-003 nosum": unsummed(False, "-m", "raid0", "-d", "raid0", others=["256M"]),
         "RAID-008 nosum": unsummed(False, "-m", "raid10", "-d", "raid10", others=["256M"] * 3), "two inline": two_inline, "CHUNK-001": moved, "RAID-008": raid10, "RAID-007": raid1c3, "RAID-010": raid5, "two states": two_states, "SB-005": old_cache, "two sums": two_sums, "three trees": three_trees,
         "three names": three_names, "long folder": long_folder, "SPACE-004": quota, "SPACE-003": v1_cache, "raid0 plain": raid0_plain, "LOG-001": logged_file, "LOG-017": logged_folder,
         "DEV-011": sprout, "DEV-016": replacing}

CHUNK, SUMS = "chunk of data", "header of (-10, 128, *) of tree 7"
LEAF = "block {} of level 0 of tree 256"
LEAF_AT = 2                                                    # which leaf of the three trees holds f20
CACHE = "device 1 byte 265158656"                              # the first page of the cache of the block group at 84082688
MOVED, CROSSING = 39010304, 39116800                           # the root of tree 5, and an address 8 KiB before a unit's end

def planted(device, at):
    """The bytes of another file at a place that no file has and that a careless reader comes to for the start of big."""
    return f"device {device} byte {at}", "planted@0", "from bytes at 0 of path /d/nested @0:65536"


BREAKS = {
    # ---- chunks
    ("CHUNK-002", 0): ("RAID-003 nosum", [planted(1, 112328704), (CHUNK, "type@24", "u64 1")],
                       "Maps the chunk on its first stripe alone: big has bytes of nested. Right: refused, a single chunk has one stripe."),
    ("CHUNK-003", 0): ("RAID-008 nosum", [planted(3, 55050240), (CHUNK, "sub_stripes@46", "u16 1")],
                       "Divides the stripes by the stored sub_stripes and takes four stripes of data for two: big has bytes of nested. Right: refused."),
    ("CHUNK-004", 0): ("RAID-003 nosum", [(CHUNK, "stripe_len@16", "u64 32768")],
                       "Changes the device every 32 KiB as the field says: big has bytes of other offsets. Right: refused."),
    ("CHUNK-005", 0): ("CHUNK-001", [(CHUNK, "length@0", "u64 0")],
                       "Takes the chunk of the next lower start and never looks at its length: big reads as if nothing were wrong. Right: refused."),
    ("CHUNK-006", 0): ("CHUNK-001", [(CHUNK, "type@24", "u64 0x100000001")],
                       "Gate. Ignores the type bit that it does not know and lists the files. Right: refused."),
    ("CHUNK-007", 0): ("RAID-003 nosum", [planted(1, 112328704), (CHUNK, "type@24", "u64 0x19")],
                       "Tests for RAID1 first and takes stripe 0 for a whole copy: big has bytes of nested. Right: refused, two profiles at once."),
    ("CHUNK-008", 0): ("RAID-003 nosum", [planted(1, 112328704), (CHUNK, "num_stripes@44", "u16 1")],
                       "Trusts the count and reads every unit from the first stripe: big has bytes of nested. Right: refused, the item has two stripes."),
    ("CHUNK-009", 0): ("CHUNK-001", [("super", "sys_chunk_array_size@160", "u32 2049")],
                       "Takes the one real entry, stops at the zeros behind it and lists the files. Right: refused, the array has 2048 bytes."),
    ("CHUNK-010", 0): ("CHUNK-001", [("super", "sys_chunk_array_size@160", "u32 128")],
                       "Reads the entry's last byte from behind the declared end and lists the files. Right: refused, the entry is cut short."),
    ("CHUNK-011", 0): ("CHUNK-001", [("array entry 0", "key type@8", "u8 216")],
                       "Takes every entry for a chunk without a look at its key and lists the files. Right: refused."),
    ("CHUNK-012", 0): ("CHUNK-001", [("array entry 0", "stripe 0 offset@73", "u64 209715200"), ("device 1 byte 209747968", "the chunk tree's root@0", "from block at 63995904 @0:16384")],
                       "Lets the chunk tree's item take the place of the array's entry and never sees that they differ: the files are listed. Right: refused."),
    ("CHUNK-013", 0): ("CHUNK-001 nosum", [("extent at 0 of path /big", "disk_bytenr@21", "u64 4194304"), ("device 1 byte 4194304", "planted@0", "from bytes at 0 of path /d/nested @0:65536")],
                       "Takes the address for a place on the device, or the nearest chunk for the right one: big returns bytes of nested. Right: the volume opens, big gives an error, the others read."),
    ("CHUNK-015", 0): ("CHUNK-001", [("chunk of metadata", "length@0", "u64 +8388608")],
                       "Has two chunks for the addresses of the chunk tree and takes the one that it finds: the files, or garbage in place of a tree block. Right: refused."),
    # ---- checksums
    ("CSUM-001", 0): ("CSUM-001", [("bytes at 0 of path /data.bin", "data@0", "flip")],
                      "Returns the bad byte, or gives up the whole file. Right: an error for the first 4 KiB of data.bin alone."),
    ("CSUM-001", 2): ("RAID-010", [("bytes at 0 of path /big", "data@0", "5a x 4096"), ("parity P of 154271744", "data@0", "a5 x 65536")],
                      "Rebuilds the bad sector from the parity and returns it without a second look: garbage. Right: an error for the first 4 KiB of big, the rest reads."),
    ("CSUM-003", 0): ("CSUM-001", [(SUMS, "key.offset@9", "u64 +4096"), (SUMS, "offset@17", "u32 +4"), (SUMS, "size@21", "u32 -4"),
                                   ("bytes at 0 of path /data.bin", "data@0", "from bytes at 8192 of path /data.bin @0:4096")],
                      "Takes a sector without an entry for one that needs none: the first 4 KiB of data.bin are those of offset 8192. Right: an error for them, the rest reads."),
    ("CSUM-004", 0): ("two sums", [("header of sum at 786432 of path /part.bin", "key.offset@9", "u64 -520192")],
                      "Takes the entry of whichever item its search ends at: false errors, or data that nothing vouches for. Right: the leaf is refused, and with this root the volume."),
    ("CSUM-005", 0): ("CSUM-001", [("root block of tree 7", "moved entries@16318", "from root block of tree 7 @16320:64"), (SUMS, "offset@17", "u32 -2"), (SUMS, "size@21", "u32 +2")],
                      "Rounds the number of entries and reads on. Right: the leaf is refused, and with this root the volume."),
    ("CSUM-006", 0): ("CSUM-001", [(SUMS, "key.offset@9", "u64 +512")],
                      "Counts the entries from a start inside a sector: each sector is held against its neighbour's checksum. Right: the leaf is refused, and with this root the volume."),
    ("CSUM-007", 0): ("CSUM-001", [("super", "csum_type@196", "u16 4")],
                      "Gate. Falls back to CRC-32C, which fits here, and lists the files. Right: refused."),
    ("CSUM-008", 0): ("CSUM-001", [("super", "flags@56", "u64 +0x8000000000")],
                      "Gate. Ignores that a change of the checksums is under way and lists the files. Right: refused."),
    ("CSUM-009", 0): ("CSUM-001", [("inode of path /data.bin", "flags@64", "u64 1"), ("sum at 0 of path /data.bin", "csum byte 0@0", "flip")],
                      "Checks every sector that has an entry and reports an error for data.bin. Right: the inode says that its data has no checksums, and the file reads whole."),
    # ---- super block
    ("SB-001", 0): ("CSUM-001", [("super", "magic@64", "0000000000000000")],
                    "Does not test the magic, or turns to the copy at 64 MiB, and lists the files. Right: no Btrfs volume."),
    ("SB-002", 0): ("CSUM-001", [("super", "label@299", "58"), ("--stale", "super", None)],
                    "Shows the label X that no checksum vouches for, or turns to the copy, and lists the files. Right: refused."),
    ("SB-003", 0): ("CSUM-001", [("super", "incompat_flags@188", "u64 +0x4000000000000000")],
                    "Gate. Ignores an incompatible feature that it does not know and lists the files. Right: refused."),
    ("SB-004", 0): ("CSUM-001", [("super", "flags@56", "u64 +0x4000000000000")],
                    "Gate. Ignores a flag that it does not know and lists the files. Right: refused."),
    ("SB-005", 0): ("CSUM-001", [("super", "sectorsize@144", "u32 6144")],
                    "Tests the range alone, and looks up checksums and the ends of files by sectors of 6144 bytes. Right: refused."),
    ("SB-006", 0): ("CSUM-001", [("super", "nodesize@148", "u32 131072"), ("super", "leafsize@152", "u32 131072")],
                    "Reads tree blocks of 128 KiB: their checksums fail, or items are looked for behind the real block. Right: refused before the first tree block."),
    ("SB-007", 0): ("CSUM-001", [("super", "root_level@198", "u8 8")],
                    "Takes the level for an index into a path of eight, or goes down eight levels from a leaf. Right: refused."),
    ("SB-008", 0): ("two states", [("super", "root@80", "from backup root -1 @0:8")],
                    "Reads the tree that lies at the address and lists a.txt, which was deleted. Right: refused, the block is of an earlier generation than the super block says."),
    ("SB-010", 0): ("SB-005", [("super", "label@299", "4c x 256")],
                    "Looks for the end of the label behind its field: 256 letters L and bytes of the next field. Right: refused, as Linux does.",
                    {"kernel_warnings_expected": True}),
    ("SB-011", 0): ("CSUM-001", [("super", "leafsize@152", "u32 4096")],
                    "Cuts the leaves at 4096 bytes and finds no item's data, or ignores the field and lists the files. Right: refused."),
    # ---- tree blocks
    ("TREE-002", 0): ("three trees", [(LEAF, "items and header@56", "from block {} of level 0 of tree 257 @56:16328")],
                      "Does not compare the generation: a/f20 has the bytes that it had before the last change. Right: an error for what lies in the leaf."),
    ("TREE-003", 0): ("TREE-001", [("slot 1 of root block of tree 5", "key.offset@9", "u64 +1")],
                      "Searches by the pointer and says of an existing name that it is not there. Right: an error for what lies in the leaf."),
    ("TREE-004", 0): ("three trees", [(LEAF, "fsid to the end@32", "from block {} of level 0 of tree 258 @32:16352")],
                      "Takes the block for the one that it asked for: a/f20 has the bytes of b/f20. Right: an error for what lies in the leaf."),
    ("TREE-005", 0): ("three trees", [(LEAF, "fsid@32", "a5 x 16"), (LEAF, "items and header@56", "from block {} of level 0 of tree 258 @56:16328")],
                      "Takes a block that another file system left: a/f20 has other bytes. Right: an error for what lies in the leaf."),
    ("TREE-006", 0): ("three trees", [(LEAF, "items and header@56", "from block {} of level 0 of tree 258 @56:16328"), (LEAF, "owner@88", "u64 7")],
                      "Takes a block that says it is the checksum tree's: a/f20 has other bytes. Right: an error for what lies in the leaf."),
    ("TREE-007", 0): ("TREE-001", [("root block of tree 5", "nritems@96", "u32 494")],
                      "Reads pointers up to and over the end of the block. Right: refused."),
    ("TREE-008", 0): ("three names", [("header of dir index of path /d/bb", "key.offset@9", "u64 2"), ("ref of path /d/bb", "index@0", "u64 2")],
                      "Has two items for one key and finds one of them: bb is listed and not found, or not listed. Right: the leaf is refused, and with this root the volume."),
    ("TREE-009", 0): ("two inline", [("header of extent at 0 of path /b.txt", "offset@17", "from header of extent at 0 of path /a.txt @17:4")],
                      "Reads the item where its header says, which is the place of another one: b.txt has the bytes of a.txt. Right: the leaf is refused, and with this root the volume."),
    ("TREE-010", 0): ("CSUM-001", [("root block of tree 5", "nritems@96", "u32 0")],
                      "Shows a volume without files. Right: refused, this tree has at least its root folder."),
    ("TREE-011", 0): ("CSUM-001", [("header of root item of tree 5", "key.type@8", "u8 133")],
                      "Shows a volume without files. Right: refused."),
    ("TREE-012", 0): ("long folder", [("header of (258, 96, 64) of tree 5", "key.offset@9", "u64 66")],
                      "Trusts the order between leaves: what it finds by a search and what a walk shows are not the same, or a name comes twice. Right: all names, each once."),
    # ---- devices
    ("DEV-001", 0): ("CHUNK-001", [(CHUNK, "stripe 0 dev_uuid@64", "aa x 16")],
                     "Finds the device by its number alone and lists the files. Right: refused, this device is not there."),
    ("DEV-002", 0): ("RAID-003", [("device item 2", "devid@0", "u64 1")],
                     "Files both devices under number 1: half of big comes from the wrong one, or the second is missing. Right: refused."),
    ("DEV-003", 0): ("CHUNK-001", [("device item 1", "total_bytes@8", "u64 +1048576"), ("super", "total_bytes@112", "u64 +1048576"), ("super", "dev_item.total_bytes@209", "u64 +1048576")],
                     "Opens an image that was cut short, and fails or returns zeros where its end is missing. Right: refused."),
    ("DEV-004", 0): ("CHUNK-001", [("super", "dev_item.fsid@283", "0f1e2d3c4b5a69788796a5b4c3d2e1f0")],
                     "Takes a device of another file system into the set and lists the files. Right: refused."),
    ("DEV-006", 0): ("DEV-011", [("device item 1", "generation@44", "u64 +1")],
                     "Uses a seed that is not in the state that the sprout was made from. Right: refused.",
                     {"kernel_warnings_expected": True}),
    ("DEV-007", 0): ("DEV-016", [("(0, 250, 0) of tree 4", "replace_state@32", "u64 3")],
                     "Takes the target of a replace that was given up for a member and reads what was copied so far. Right: refused, as long as that disk is among the others."),
    ("DEV-008", 0): ("CHUNK-001", [("super", "num_devices@136", "u64 2")],
                     "Waits for a second device and refuses a volume that is whole. Right: counts the device items, warns, and reads all files."),
    # ---- accounting
    ("SPACE-002", 0): ("CSUM-001", [("(13631488, 198, 8388608) of tree 10", "extent_count@0", "u32 1000")],
                       "Refuses a volume for a count that only a writer needs. Right: both files read."),
    ("SPACE-003", 0): ("SPACE-004", [("(0, 242, 256) of tree 8", "rfer@8", "u64 12345")],
                       "Refuses a volume for its quota counts, or reports 12345 bytes as the size of s1. Right: all files read."),
    ("SPACE-005", 0): ("SPACE-003", [(CACHE, "offset of entry 1@89", "u64 84082688"), (CACHE, "crc of page 0@0", f"crc32c from {CACHE} @64:4032")],
                       "Refuses a volume for a cache that only a writer needs. Right: all files read."),
    # ---- layouts
    ("RAID-001", 0): ("RAID-007", [(CHUNK, "type@24", "u64 0x41"), (CHUNK, "sub_stripes@46", "u16 2"), ("block group of data", "flags@16", "u64 0x41")],
                      "Makes two pairs of three stripes: the second 64 KiB of big come from the third device. Right: one pair, and a stripe that nothing uses: big reads whole."),
    ("RAID-002", 0): ("raid0 plain", [(f"block at {CROSSING}", "whole@0", f"from block at {MOVED} @0:16384"), (f"block at {CROSSING}", "bytenr@48", f"u64 {CROSSING}"),
                                      ("root item of tree 5", "bytenr@176", f"u64 {CROSSING}"), (f"insert ({CROSSING}, 169, 0) of tree 2", f"from ({MOVED}, 169, 0) of tree 2 @0:33", None),
                                      (f"delete ({MOVED}, 169, 0) of tree 2", None, None)],
                      "Maps the first byte of the block and reads the rest from the same device: its checksum fails. Right: half of the root of tree 5 lies on each device, and all files read."),
    # ---- the log
    ("LOG-001", 0): ("LOG-001", [("root block of the log root", "generation@80", "u64 -1")],
                     "Replays a log of an earlier commit, or passes over it and shows the volume without new. Right: refused; with the log left out it opens, without new."),
    ("LOG-002", 0): ("LOG-017", [("(*, 72, 4) of the log of 5", "end@0", "u64 0")],
                     "Asks for the range behind the end and gets the same one again, for ever; or takes it for empty and still shows f03. Right: an error, or the volume without the log."),
}
for k in ("TREE-002", "TREE-004", "TREE-005", "TREE-006"):     # the leaf that holds a/f20
    base, edits, shows = BREAKS[k, 0]
    BREAKS[k, 0] = base, [tuple(w.format(LEAF_AT) for w in e) for e in edits], shows
