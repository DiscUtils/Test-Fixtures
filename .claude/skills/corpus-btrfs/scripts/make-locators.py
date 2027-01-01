#!/usr/bin/env python3
"""Write locators.tsv (record-format section 5) for btrfs.

Usage (from the repository root): python make-locators.py [--lists .corpus-work/btrfs/lists/on-disk] [--out locators.tsv]
Needs: struct-fields.tsv and constants.tsv (columns item group value key ref how notes; struct-fields `group` is the struct name,
`value` is offset:size). Exits non-zero when a struct, a *_KEY constant or a tree objectid of the lists is neither mapped nor
excluded, or a mapped name is not in the lists.

Columns `structure size locator kind pointer`; kind `fixed` (a place the geometry gives) or `field` (found through a field, a key
or a path). `size` is the byte size only for structures of one fixed size (from struct-fields), else empty.
Self-check: the rows written equal structs + trees + items + extra rows, and every structure name is unique.
"""
import argparse
import csv
import sys
from pathlib import Path

PHYS = "; bytes: logical L -> chunk map -> (devid, physical) of copy n (DUP, RAID1*, RAID10) or of the stripe holding it (RAID0, 5, 6)"
BLOCK = "the tree block (nodesize bytes) at logical L" + PHYS + "; its csum is at bytes 0..32 of the block"
ITEM = "the item of key {key} in {tree}: descend from the root block of that tree by key to the leaf; the item data is at byte 101 + btrfs_item.offset of that leaf" + PHYS

# tree name -> (objectid constant, how its root is found)
TREES = {
    "root tree": ("BTRFS_ROOT_TREE_OBJECTID", "super root (level root_level)"),
    "chunk tree": ("BTRFS_CHUNK_TREE_OBJECTID", "super chunk_root (level chunk_root_level); its blocks lie in SYSTEM chunks, mapped by sys_chunk_array"),
    "extent tree": ("BTRFS_EXTENT_TREE_OBJECTID", "ROOT_ITEM (2, 132, *) of the root tree, bytenr"),
    "dev tree": ("BTRFS_DEV_TREE_OBJECTID", "ROOT_ITEM (4, 132, *) of the root tree, bytenr"),
    "fs tree": ("BTRFS_FS_TREE_OBJECTID", "ROOT_ITEM (5, 132, *) of the root tree, bytenr"),
    "csum tree": ("BTRFS_CSUM_TREE_OBJECTID", "ROOT_ITEM (7, 132, *) of the root tree, bytenr"),
    "quota tree": ("BTRFS_QUOTA_TREE_OBJECTID", "ROOT_ITEM (8, 132, *) of the root tree, bytenr"),
    "uuid tree": ("BTRFS_UUID_TREE_OBJECTID", "ROOT_ITEM (9, 132, *) of the root tree, bytenr"),
    "free space tree": ("BTRFS_FREE_SPACE_TREE_OBJECTID", "ROOT_ITEM (10, 132, *) of the root tree, bytenr"),
    "block group tree": ("BTRFS_BLOCK_GROUP_TREE_OBJECTID", "ROOT_ITEM (11, 132, *) of the root tree, bytenr"),
    "raid stripe tree": ("BTRFS_RAID_STRIPE_TREE_OBJECTID", "ROOT_ITEM (12, 132, *) of the root tree, bytenr"),
    "remap tree": ("BTRFS_REMAP_TREE_OBJECTID", "super remap_root (level remap_root_level)"),
    "log root tree": ("BTRFS_TREE_LOG_OBJECTID", "super log_root (level log_root_level)"),
    "log tree": ("BTRFS_TREE_LOG_OBJECTID", "ROOT_ITEM (-6, 132, subvolume id) of the log root tree, bytenr"),
    "tree reloc tree": ("BTRFS_TREE_RELOC_OBJECTID", "ROOT_ITEM (-8, 132, subvolume id) of the root tree, bytenr"),
    "data reloc tree": ("BTRFS_DATA_RELOC_TREE_OBJECTID", "ROOT_ITEM (-9, 132, *) of the root tree, bytenr"),
    "subvolume tree": ("BTRFS_FIRST_FREE_OBJECTID", "ROOT_ITEM (subvolume or snapshot id >= 256, 132, *) of the root tree, bytenr"),
}
NOT_TREES = {"BTRFS_CSUM_CHANGE_OBJECTID", "BTRFS_ROOT_TREE_DIR_OBJECTID", "BTRFS_DEV_STATS_OBJECTID", "BTRFS_BALANCE_OBJECTID",
             "BTRFS_ORPHAN_OBJECTID", "BTRFS_TREE_LOG_FIXUP_OBJECTID", "BTRFS_EXTENT_CSUM_OBJECTID", "BTRFS_FREE_SPACE_OBJECTID",
             "BTRFS_FREE_INO_OBJECTID", "BTRFS_LAST_FREE_OBJECTID", "BTRFS_FIRST_CHUNK_TREE_OBJECTID", "BTRFS_DEV_ITEMS_OBJECTID",
             "BTRFS_BTREE_INODE_OBJECTID", "BTRFS_EMPTY_SUBVOL_DIR_OBJECTID"}

# item name -> (key constant, key, tree)
FS = "the subvolume (fs) tree of subvolume S"
ITEMS = {
    "inode item": ("BTRFS_INODE_ITEM_KEY", "(ino of path P, 1, 0)", FS),
    "inode ref item": ("BTRFS_INODE_REF_KEY", "(ino, 12, parent ino)", FS),
    "inode extref item": ("BTRFS_INODE_EXTREF_KEY", "(ino, 13, hash of parent and name)", FS),
    "xattr item": ("BTRFS_XATTR_ITEM_KEY", "(ino, 24, name hash)", FS),
    "verity descriptor item": ("BTRFS_VERITY_DESC_ITEM_KEY", "(ino, 36, offset)", FS),
    "verity merkle item": ("BTRFS_VERITY_MERKLE_ITEM_KEY", "(ino, 37, offset)", FS),
    "fscrypt inode context item": ("BTRFS_FSCRYPT_INODE_CTX_KEY", "(ino, 41, offset)", FS),
    "fscrypt context item": ("BTRFS_FSCRYPT_CTX_KEY", "(ino, 42, offset)", FS),
    "orphan item": ("BTRFS_ORPHAN_ITEM_KEY", "(-5 orphan objectid, 48, ino or subvolume id)", "the fs tree of S or the root tree"),
    "dir log item": ("BTRFS_DIR_LOG_ITEM_KEY", "(dir ino, 60, offset)", "the log tree of S"),
    "dir log index item": ("BTRFS_DIR_LOG_INDEX_KEY", "(dir ino, 72, first index)", "the log tree of S"),
    "dir item": ("BTRFS_DIR_ITEM_KEY", "(dir ino, 84, crc32c name hash)", FS),
    "dir index item": ("BTRFS_DIR_INDEX_KEY", "(dir ino, 96, index)", FS),
    "file extent item": ("BTRFS_EXTENT_DATA_KEY", "(ino, 108, file offset) covering offset O of path P", FS),
    "csum item type 120": ("BTRFS_CSUM_ITEM_KEY", "(objectid, 120, offset), the key type defined beside EXTENT_CSUM 128", "any tree"),
    "csum item": ("BTRFS_EXTENT_CSUM_KEY", "(-10 extent csum objectid, 128, logical start) covering logical L", "the csum tree"),
    "root item": ("BTRFS_ROOT_ITEM_KEY", "(tree id, 132, offset)", "the root tree (or log root tree)"),
    "root backref item": ("BTRFS_ROOT_BACKREF_KEY", "(subvolume id, 144, parent id)", "the root tree"),
    "root ref item": ("BTRFS_ROOT_REF_KEY", "(parent id, 156, subvolume id)", "the root tree"),
    "extent item": ("BTRFS_EXTENT_ITEM_KEY", "(logical, 168, length)", "the extent tree"),
    "metadata item": ("BTRFS_METADATA_ITEM_KEY", "(logical, 169, level)", "the extent tree"),
    "extent owner ref": ("BTRFS_EXTENT_OWNER_REF_KEY", "(logical, 172, root id), inline in the extent item", "the extent tree"),
    "tree block ref": ("BTRFS_TREE_BLOCK_REF_KEY", "(logical, 176, root id), inline or keyed", "the extent tree"),
    "extent ref v0 item": ("BTRFS_EXTENT_REF_V0_KEY", "(logical, 180, offset)", "the extent tree"),
    "extent data ref": ("BTRFS_EXTENT_DATA_REF_KEY", "(logical, 178, hash), inline or keyed", "the extent tree"),
    "shared block ref": ("BTRFS_SHARED_BLOCK_REF_KEY", "(logical, 182, parent logical), inline or keyed", "the extent tree"),
    "shared data ref": ("BTRFS_SHARED_DATA_REF_KEY", "(logical, 184, parent logical), inline or keyed", "the extent tree"),
    "block group item": ("BTRFS_BLOCK_GROUP_ITEM_KEY", "(chunk logical, 192, length)", "the extent tree or the block group tree"),
    "free space info item": ("BTRFS_FREE_SPACE_INFO_KEY", "(block group start, 198, length)", "the free space tree"),
    "free space extent item": ("BTRFS_FREE_SPACE_EXTENT_KEY", "(start, 199, length)", "the free space tree"),
    "free space bitmap item": ("BTRFS_FREE_SPACE_BITMAP_KEY", "(start, 200, length)", "the free space tree"),
    "dev extent item": ("BTRFS_DEV_EXTENT_KEY", "(devid, 204, physical start)", "the dev tree"),
    "dev item": ("BTRFS_DEV_ITEM_KEY", "(1, 216, devid n)", "the chunk tree"),
    "chunk item": ("BTRFS_CHUNK_ITEM_KEY", "(256, 228, chunk logical) covering logical L", "the chunk tree"),
    "raid stripe item": ("BTRFS_RAID_STRIPE_KEY", "(logical, 230, length)", "the raid stripe tree"),
    "identity remap item": ("BTRFS_IDENTITY_REMAP_KEY", "(logical, 234, length)", "the remap tree"),
    "remap item": ("BTRFS_REMAP_KEY", "(logical, 235, length)", "the remap tree"),
    "remap backref item": ("BTRFS_REMAP_BACKREF_KEY", "(new logical, 236, length)", "the remap tree"),
    "qgroup status item": ("BTRFS_QGROUP_STATUS_KEY", "(0, 240, 0)", "the quota tree"),
    "qgroup info item": ("BTRFS_QGROUP_INFO_KEY", "(0, 242, qgroup id)", "the quota tree"),
    "qgroup limit item": ("BTRFS_QGROUP_LIMIT_KEY", "(0, 244, qgroup id)", "the quota tree"),
    "qgroup relation item": ("BTRFS_QGROUP_RELATION_KEY", "(qgroup id, 246, qgroup id)", "the quota tree"),
    "balance item": ("BTRFS_BALANCE_ITEM_KEY", "(-4 balance objectid, 248, 0)", "the root tree"),
    "temporary item": ("BTRFS_TEMPORARY_ITEM_KEY", "(objectid, 248, offset)", "the root tree"),
    "dev stats item": ("BTRFS_DEV_STATS_KEY", "(0, 249, devid n)", "the dev tree"),
    "persistent item": ("BTRFS_PERSISTENT_ITEM_KEY", "(objectid, 249, offset)", "the dev tree"),
    "dev replace item": ("BTRFS_DEV_REPLACE_KEY", "(0, 250, 0)", "the dev tree"),
    "string item": ("BTRFS_STRING_ITEM_KEY", "(objectid, 253, offset)", "any tree"),
}
# key types with no item of their own name besides these: the uuid tree keys are defined outside the constants list
UUID_ITEM = ("uuid item", "the item of key (uuid bytes 0..8, 251 or 252, uuid bytes 8..16) in the uuid tree")

IN = "inside its item, "
STRUCTS = {
    "btrfs_super_block": ("fixed", "the primary super block: byte 65536 (64 KiB) of device n, 4096 bytes; csum at bytes 0..32 covers the rest", True),
    "btrfs_header": ("field", "the header (bytes 0..101) of the tree block at logical L" + PHYS, True),
    "btrfs_leaf": ("field", "the leaf (level 0) holding key (objectid, type, offset) of tree T: header, then item headers from byte 101" + PHYS, False),
    "btrfs_node": ("field", "the internal node (level > 0) of tree T on the path to a key: header, then key pointers from byte 101" + PHYS, False),
    "btrfs_item": ("field", "item header i of a leaf: byte 101 + 25 * i of the leaf block; data at byte 101 + offset" + PHYS, True),
    "btrfs_key_ptr": ("field", "key pointer i of a node: byte 101 + 33 * i of the node block (key, blockptr, generation)" + PHYS, True),
    "btrfs_disk_key": ("field", "the key at the start of item header i of a leaf or of key pointer i of a node" + PHYS, True),
    "btrfs_root_backup": ("fixed", "backup root i (0..3) of a super block copy: byte 2859 + 168 * i of that copy", True),
    "btrfs_chunk": ("field", "the chunk item (256, 228, chunk logical) of the chunk tree, or an entry of the super sys_chunk_array", False),
    "btrfs_stripe": ("field", "stripe n of a chunk item or sys_chunk_array entry: byte 48 + 32 * n of the chunk (devid, offset, dev_uuid)", True),
    "btrfs_dev_item": ("field", "the dev item (1, 216, devid) of the chunk tree; also embedded at byte 201 of each super block copy", True),
    "btrfs_timespec": ("field", "a timestamp of an inode item (atime, ctime, mtime, otime) or of a root item", True),
    "btrfs_csum_item": ("field", "checksum i of the csum item covering logical L: byte i * csum_size of the item data, i = (L - key.offset) / sectorsize", False),
    "btrfs_inode_item": ("field", "the data of the inode item of path P in subvolume S; also embedded at the start of a root item", True),
    "btrfs_root_item": ("field", "the data of the ROOT_ITEM of the tree or subvolume in the root tree", False),
    "btrfs_root_ref": ("field", "the data of a ROOT_REF or ROOT_BACKREF item of subvolume S, name follows", False),
    "btrfs_inode_ref": ("field", "entry n of an INODE_REF item, name follows", False),
    "btrfs_inode_extref": ("field", "entry n of an INODE_EXTREF item, name follows", False),
    "btrfs_dir_item": ("field", "entry n of a dir item, dir index or xattr item (by name), name and data follow", False),
    "btrfs_dir_log_item": ("field", "the data of a dir log item or dir log index item of the log tree", True),
    "btrfs_file_extent_item": ("field", "the data of the file extent item covering offset O of path P; inline data starts at byte 21", False),
    "btrfs_extent_item": ("field", "the start of the data of an extent item or metadata item of the extent tree; inline refs follow", False),
    "btrfs_extent_item_v0": ("field", "the data of a pre-v1 extent item of the extent tree", False),
    "btrfs_extent_inline_ref": ("field", IN + "inline ref n after btrfs_extent_item (and tree block info) of an extent or metadata item", False),
    "btrfs_tree_block_info": ("field", IN + "after btrfs_extent_item of an EXTENT_ITEM of a tree block without skinny metadata", True),
    "btrfs_extent_data_ref": ("field", IN + "an inline ref of type 178 or the data of a keyed EXTENT_DATA_REF item", True),
    "btrfs_shared_data_ref": ("field", IN + "an inline ref of type 184 or the data of a keyed SHARED_DATA_REF item", True),
    "btrfs_extent_owner_ref": ("field", IN + "the inline owner ref (type 172) of an extent item (simple quotas)", True),
    "btrfs_dev_extent": ("field", "the data of the dev extent item (devid, 204, physical) of the dev tree", True),
    "btrfs_block_group_item": ("field", "the data of the block group item of chunk logical L", True),
    "btrfs_block_group_item_v2": ("field", "the data of the block group item of chunk logical L with the remap tree", True),
    "btrfs_free_space_info": ("field", "the data of a free space info item of the free space tree", True),
    "btrfs_free_space_header": ("field", "the data of the item (-11 free space objectid, 0, block group start) of the root tree (v1 space cache)", True),
    "btrfs_free_space_entry": ("field", "entry n of the v1 space cache file of a block group: in the file data of the cache inode named by its btrfs_free_space_header", True),
    "btrfs_dev_stats_item": ("field", "the data of the dev stats item (0, 249, devid) of the dev tree", False),
    "btrfs_dev_replace_item": ("field", "the data of the dev replace item (0, 250, 0) of the dev tree", True),
    "btrfs_balance_item": ("field", "the data of the balance item (-4, 248, 0) of the root tree", True),
    "btrfs_disk_balance_args": ("field", IN + "the data, meta or sys arguments of the balance item", True),
    "btrfs_qgroup_status_item": ("field", "the data of the qgroup status item of the quota tree", False),
    "btrfs_qgroup_info_item": ("field", "the data of the qgroup info item of the quota tree", True),
    "btrfs_qgroup_limit_item": ("field", "the data of the qgroup limit item of the quota tree", True),
    "btrfs_stripe_extent": ("field", "the data of a raid stripe item of the raid stripe tree", False),
    "btrfs_raid_stride": ("field", "stride n of a raid stripe item: byte 16 * n of its data (devid, physical)", True),
    "btrfs_remap_item": ("field", "the data of a remap or remap backref item of the remap tree", True),
    "btrfs_verity_descriptor_item": ("field", "the data of the verity descriptor item (ino, 36, 0) of the subvolume tree", True),
}

SB = "linux:include/uapi/linux/btrfs_tree.h:676"
MIRROR = "linux:fs/btrfs/disk-io.h:38"
VOL = "linux:fs/btrfs/volumes.c:7231"
HDR = "linux:include/uapi/linux/btrfs_tree.h:490"
# (structure, size, locator, kind, pointer) for places with no struct or key of their own
EXTRA = [
    ("super block", "4096", "the primary super block copy of device n: byte 65536 of that device (not chunk-mapped)", "fixed", MIRROR),
    ("super block copy 1", "4096", "the second super block copy of device n: byte 67108864 (64 MiB) of that device, if the device is that large", "fixed", MIRROR),
    ("super block copy 2", "4096", "the third super block copy of device n: byte 274877906944 (256 GiB) of that device, if the device is that large", "fixed", MIRROR),
    ("system chunk array", "2048", "sys_chunk_array: byte 811 of a super block copy, sys_chunk_array_size bytes used: pairs of btrfs_disk_key and btrfs_chunk with its stripes", "fixed", SB),
    ("system chunk array entry", "", "entry n of sys_chunk_array of a super block copy: found by walking the pairs from byte 811, matched by key.offset = chunk logical", "field", SB),
    ("backup roots", "672", "super_roots: byte 2859 of a super block copy, four btrfs_root_backup of 168 bytes", "fixed", SB),
    ("super dev item", "98", "the dev item of this device embedded at byte 201 of each super block copy of it", "fixed", SB),
    ("tree block", "", BLOCK, "field", HDR),
    ("root block", "", "the root block of tree T (super root, chunk_root, log_root or remap_root, or ROOT_ITEM bytenr in the root tree)" + PHYS, "field", SB),
    ("leaf header", "101", "the header of the leaf holding key (objectid, type, offset) of tree T" + PHYS, "field", HDR),
    ("node header", "101", "the header of an internal node of tree T" + PHYS, "field", HDR),
    ("item header", "25", "item header of key (objectid, type, offset) in its leaf of tree T: byte 101 + 25 * slot" + PHYS, "field", "linux:include/uapi/linux/btrfs_tree.h:556"),
    ("item data", "", "the data of the item of key (objectid, type, offset) of tree T: byte 101 + btrfs_item.offset of its leaf, btrfs_item.size bytes" + PHYS, "field", "linux:include/uapi/linux/btrfs_tree.h:556"),
    ("node key pointer", "33", "key pointer of the node of tree T that leads to key K: byte 101 + 33 * slot" + PHYS, "field", "linux:include/uapi/linux/btrfs_tree.h:578"),
    ("data extent", "", "the data of the file extent covering offset O of path P: logical disk_bytenr, disk_num_bytes long (compressed: the stored stream)" + PHYS, "field", "linux:include/uapi/linux/btrfs_tree.h:1082"),
    ("inline data", "", "the inline data of the file extent item of path P: from byte 21 of the item data (compressed if so marked)" + PHYS, "field", "linux:include/uapi/linux/btrfs_tree.h:1082"),
    ("data sector", "", "the data sector at logical L (sectorsize bytes)" + PHYS, "field", VOL),
    ("copy", "", "copy n (mirror number, from 1) of logical L in a DUP, RAID1, RAID1C3, RAID1C4 or RAID10 chunk: (devid, physical) through the chunk item of L; an edit of one copy leaves the others", "field", VOL),
    ("stripe", "", "stripe n of the chunk covering logical L: devid and physical offset from btrfs_stripe n of its chunk item; stripe unit 65536 bytes", "field", VOL),
    ("parity stripe P", "65536", "the P stripe of full stripe F of a RAID5 or RAID6 chunk: chunk stripe (F + data_stripes) % num_stripes, at physical stripe.offset + F * 65536 of that device; data stripe d is on stripe (F + d) % num_stripes", "field", VOL),
    ("parity stripe Q", "65536", "the Q stripe of full stripe F of a RAID6 chunk: chunk stripe (F + data_stripes + 1) % num_stripes, at physical stripe.offset + F * 65536 of that device", "field", VOL),
    ("csum entry", "", "the checksum of the data sector at logical L: byte ((L - key.offset) / sectorsize) * csum_size of the csum item covering L in the csum tree (size 4, 8 or 32 by csum_type)" + PHYS, "field", "linux:include/uapi/linux/btrfs_tree.h:1131"),
    ("v1 space cache", "", "the file data of the space cache inode named by the free space header of block group B (root tree item -11, 0, B): located as a data extent", "field", "linux:include/uapi/linux/btrfs_tree.h:747"),
    ("device", "", "the whole device n at physical offset X (devid from its super dev item)", "fixed", SB),
]


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f, delimiter="\t", quoting=csv.QUOTE_NONE))
    if not rows or rows[0][:6] != ["item", "group", "value", "key", "ref", "how"]:
        sys.exit(f"unexpected header in {path}")
    return [r for r in rows[1:] if r and r[0]]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/btrfs/lists/on-disk")
    ap.add_argument("--out", default="locators.tsv")
    args = ap.parse_args()
    refs, sizes = {}, {}
    for r in read(Path(args.lists) / "struct-fields.tsv"):
        refs.setdefault(r[1], r[4])
        off, n = (int(x) for x in r[2].split(":"))
        sizes[r[1]] = max(sizes.get(r[1], 0), off + n)
    const = {r[0]: r[4] for r in read(Path(args.lists) / "constants.tsv")}
    keys = {c for c in const if c.endswith("_KEY")}
    oids = {c for c in const if c.endswith("_OBJECTID")}
    problems = {
        "structs unmapped": set(refs) - set(STRUCTS), "structs stale": set(STRUCTS) - set(refs),
        "keys unmapped": keys - {v[0] for v in ITEMS.values()}, "keys stale": {v[0] for v in ITEMS.values()} - keys,
        "objectids unmapped": oids - {v[0] for v in TREES.values()} - NOT_TREES,
        "objectids stale": ({v[0] for v in TREES.values()} | NOT_TREES) - oids,
    }
    bad = {k: sorted(v) for k, v in problems.items() if v}
    if bad:
        sys.exit(f"lists changed: {bad}")
    rows = [(n, str(sizes[n]) if fixed else "", loc, kind, refs[n]) for n, (kind, loc, fixed) in STRUCTS.items()]
    for name, (c, root) in TREES.items():
        rows.append((name, "", f"a block of the {name}: root by {root}; deeper blocks by btrfs_key_ptr.blockptr" + PHYS, "field", const[c]))
    for name, (c, key, tree) in ITEMS.items():
        rows.append((name, "", ITEM.format(key=key, tree=tree), "field", const[c]))
    rows.append((UUID_ITEM[0], "", UUID_ITEM[1] + PHYS, "field", const["BTRFS_UUID_TREE_OBJECTID"]))
    rows += EXTRA
    names = [r[0] for r in rows]
    if len(set(names)) != len(names) or len(rows) != len(refs) + len(TREES) + len(ITEMS) + 1 + len(EXTRA):
        dup = sorted({n for n in names if names.count(n) > 1})
        sys.exit(f"self-check: duplicate names {dup} or row count mismatch")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for r in sorted(rows):
            f.write("\t".join(r) + "\n")
    print(f"rows={len(rows)} structs={len(refs)} trees={len(TREES)} items={len(ITEMS) + 1} extra={len(EXTRA)}")


if __name__ == "__main__":
    main()
