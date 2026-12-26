#!/usr/bin/env python3
"""Write catalog/ext4/locators.tsv (record-format section 5, SI-091).

Usage:
    python .claude/skills/corpus-ext4/scripts/make-locators.py [--lists .corpus-work/ext4/lists/on-disk] [--out catalog/ext4/locators.tsv]

Columns `structure size locator kind pointer`. One row per structure an edit reaches; `kind` is the reference kind of
rules.md section 5: `fixed` (a position the geometry gives), `field-block` (the block named by a field of another structure),
`file-offset` (the block mapping a file offset of an inode), `in-inode` (bytes inside the inode record). The pointer is the first
anchor row of the struct in the on-disk lists. `size` is left empty: the catalog's edit offsets are relative to the structure named, to its block or to the inode, so no one size checks them.
"""
import argparse
import csv
import glob
from pathlib import Path

SB = "byte 1024 of the device for the primary; a backup at the first block of each backup group (s_first_data_block + n * s_blocks_per_group)"
GD = "descriptor g at block s_first_data_block + 1 (the block after the superblock's), offset g * s_desc_size; with meta_bg at the first, second and last group of the metagroup"
INODE = "inode n at the bg_inode_table block of group (n - 1) / s_inodes_per_group, plus ((n - 1) % s_inodes_per_group) * s_inode_size"
DIRB = "an entry inside a directory block: the block mapping file offset <n> of the directory's inode"
EXTN = "a node of the extent tree: the root in i_block of the inode, a deeper node the block named by ei_leaf_lo and ei_leaf_hi of its parent index"
XB = "the xattr block named by i_file_acl_lo and i_file_acl_high of the inode"
XI = "the in-inode xattr area: the bytes of the inode after 128 + i_extra_isize"
JB = "a journal block: the block mapping file offset <n> * block size of the journal inode (s_journal_inum)"
FCB = "a fast-commit block: the block mapping file offset <n> * block size of the journal inode, in the area after the jbd2 blocks (s_num_fc_blks)"
QF = "a block of the quota file: the block mapping file offset <n> of the quota inode (s_usr_quota_inum, s_grp_quota_inum or s_prj_quota_inum)"
ROWS = [
    ("ext4_super_block", "", SB, "fixed"),
    ("ext2_super_block", "", SB, "fixed"),
    ("ext4_group_desc", "", GD, "fixed"),
    ("ext4_inode", "", INODE, "field-block"),
    ("ext2_inode", "", INODE, "field-block"),
    ("ext2_inode_large", "", INODE, "field-block"),
    ("ext4_dir_entry_2", "", DIRB, "file-offset"),
    ("ext4_dir_entry", "", DIRB, "file-offset"),
    ("ext4_dir_entry_tail", "", DIRB + ", the last 12 bytes of the block", "file-offset"),
    ("ext4_dir_entry_hash", "", DIRB, "file-offset"),
    ("fake_dirent", "", DIRB, "file-offset"),
    ("dx_root", "", DIRB + " 0 of an indexed directory", "file-offset"),
    ("dx_root_info", "", DIRB + " 0, at offset 24", "file-offset"),
    ("dx_node", "", DIRB, "file-offset"),
    ("dx_entry", "", DIRB, "file-offset"),
    ("dx_countlimit", "", DIRB, "file-offset"),
    ("dx_tail", "", DIRB + ", after the dx_entry array", "file-offset"),
    ("ext4_extent_header", "", EXTN, "field-block"),
    ("ext4_extent", "", EXTN, "field-block"),
    ("extent", "", EXTN, "field-block"),
    ("ext4_extent_idx", "", EXTN, "field-block"),
    ("ext4_extent_tail", "", EXTN + ", the 4 bytes after the last possible entry", "field-block"),
    ("ext4_xattr_header", "", XB, "field-block"),
    ("ext4_xattr_entry", "", XB + ", or the in-inode area", "field-block"),
    ("ext4_xattr_ibody_header", "", XI, "in-inode"),
    ("ext4_xattr_ibody", "", XI, "in-inode"),
    ("ext4_acl_header", "", "the value of the system.posix_acl_access or _default xattr", "field-block"),
    ("ext4_acl_entry_short", "", "the value of the system.posix_acl_access or _default xattr", "field-block"),
    ("posix_acl_xattr_header", "", "the value of the system.posix_acl_access or _default xattr", "field-block"),
    ("journal_superblock_t", "", JB.replace("<n> * block size", "0"), "file-offset"),
    ("journal_header_t", "", JB, "file-offset"),
    ("commit_header", "", JB, "file-offset"),
    ("jbd2_journal_revoke_header_t", "", JB, "file-offset"),
    ("journal_block_tag_t", "", JB + ", after the 12-byte header of a descriptor block", "file-offset"),
    ("journal_block_tag3_t", "", JB + ", after the 12-byte header of a descriptor block", "file-offset"),
    ("jbd2_journal_block_tail", "", JB + ", the last 4 bytes of the block", "file-offset"),
    ("mmp_struct", "", "the block s_mmp_block of the volume", "field-block"),
    ("ext4_fc_tl", "", FCB, "file-offset"),
    ("ext4_fc_head", "", FCB, "file-offset"),
    ("ext4_fc_tail", "", FCB, "file-offset"),
    ("ext4_fc_inode", "", FCB, "file-offset"),
    ("ext4_fc_dentry_info", "", FCB, "file-offset"),
    ("ext4_fc_add_range", "", FCB, "file-offset"),
    ("ext4_fc_del_range", "", FCB, "file-offset"),
    ("v2_disk_dqheader", "", QF + " 0", "file-offset"),
    ("v2_disk_dqinfo", "", QF + " 0, at offset 8", "file-offset"),
    ("qt_disk_dqdbheader", "", QF, "file-offset"),
    ("v2r1_disk_dqblk", "", QF, "file-offset"),
    ("ext4_orphan_block_tail", "", "the last 8 bytes of a block of the orphan file: the block mapping file offset <n> of inode s_orphan_file_inum", "file-offset"),
    ("fscrypt_context_v1", "", XI + ", or the xattr block: the value of the xattr of index 9, name c", "field-block"),
    ("fscrypt_context_v2", "", XI + ", or the xattr block: the value of the xattr of index 9, name c", "field-block"),
    ("fsverity_descriptor", "", "the verity descriptor: after the Merkle tree, at the offset in the 4 bytes before the end of the metadata (the block mapping file offset <n> of the inode)", "file-offset"),
    ("undo_header", "", "the start of an e2undo file (file offset 0)", "fixed"),
    ("undo_key_block", "", "a key block of an e2undo file (the block after the header, blocks by key count)", "fixed"),
    ("inode bitmap", "", "the block named by bg_inode_bitmap_lo and bg_inode_bitmap_hi of the descriptor of group g", "field-block"),
    ("block bitmap", "", "the block named by bg_block_bitmap_lo and bg_block_bitmap_hi of the descriptor of group g", "field-block"),
    ("inode table", "", "the blocks named by bg_inode_table_lo and bg_inode_table_hi of the descriptor of group g", "field-block"),
    ("boot area", "", "the first 1024 bytes of the device, before the primary superblock", "fixed"),
    ("indirect block", "", "the block named by an i_block slot 12, 13 or 14 of the inode, or by an entry of a parent indirect block", "field-block"),
    ("journal descriptor block", "", JB, "file-offset"),
    ("journal superblock", "", "journal block 0: the block mapping file offset 0 of the journal inode (or block 0 of the journal device)", "file-offset"),
    ("journal block", "", JB, "file-offset"),
    ("journal file block", "", JB, "file-offset"),
    ("fc area block", "", FCB, "file-offset"),
    ("first fast-commit block", "", FCB, "file-offset"),
    ("quota file", "", QF, "file-offset"),
    ("quota tree block", "", QF, "file-offset"),
    ("xattr block", "", XB, "field-block"),
    ("xattr entry", "", XB + ", or the in-inode area", "field-block"),
    ("in-inode xattr value area", "", XI, "in-inode"),
    ("verity descriptor size trailer", "", "the last 4 bytes of the verity metadata, after the descriptor: the block mapping file offset <n> of the inode", "file-offset"),
    ("data block", "", "a data block of the inode: the block mapping file offset <n> of the inode", "file-offset"),
    ("directory block", "", DIRB, "file-offset"),
    ("inserted tag", "", FCB, "file-offset"),
    ("orphan file block", "", "a block of the orphan file: the block mapping file offset <n> of inode s_orphan_file_inum", "file-offset"),
    ("block", "", "a whole block of the volume: block number b at byte b * block size", "fixed"),
]


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--lists", default=".corpus-work/ext4/lists/on-disk")
    ap.add_argument("--out", default="catalog/ext4/locators.tsv")
    args = ap.parse_args()
    refs = {}
    for f in sorted(glob.glob(str(Path(args.lists) / "*.tsv"))):
        with open(f, encoding="utf-8", newline="") as fh:
            rows = list(csv.reader(fh, delimiter="\t"))
        head = rows[0]
        for r in rows[1:]:
            d = dict(zip(head, r))
            if "group" in d and "ref" in d:
                refs.setdefault(d["group"], d["ref"])
    alias = {"inode bitmap": "ext4_group_desc", "block bitmap": "ext4_group_desc", "inode table": "ext4_group_desc",
             "boot area": "ext4_super_block", "indirect block": "ext4_inode", "data block": "ext4_inode", "ext2_super_block": "ext4_super_block",
             "ext2_inode": "ext4_inode", "ext2_inode_large": "ext4_inode", "block": "ext4_super_block", "undo_header": "ext4_super_block",
             "undo_key_block": "ext4_super_block", "directory block": "ext4_dir_entry_2", "ext4_xattr_ibody": "ext4_xattr_ibody_header",
             "verity descriptor size trailer": "fsverity_descriptor", "inserted tag": "ext4_fc_tl", "fc area block": "ext4_fc_tl",
             "first fast-commit block": "ext4_fc_tl", "quota file": "v2_disk_dqinfo", "quota tree block": "qt_disk_dqdbheader",
             "xattr block": "ext4_xattr_header", "xattr entry": "ext4_xattr_entry", "in-inode xattr value area": "ext4_xattr_ibody_header"}
    for n in ("journal descriptor block", "journal superblock", "journal block", "journal file block"):
        alias[n] = "journal_superblock_t"
    for n, a in alias.items():
        if n not in refs and a in refs:
            refs[n] = refs[a]
    fallback = refs.get("ext4_super_block", "")
    with open(args.out, "w", encoding="utf-8", newline="\n") as f:
        f.write("structure\tsize\tlocator\tkind\tpointer\n")
        for name, size, loc, kind in ROWS:
            f.write(f"{name}\t{size}\t{loc}\t{kind}\t{refs.get(name, fallback)}\n")
    print(f"rows={len(ROWS)} no-own-pointer={[n for n, *_ in ROWS if n not in refs]}")


if __name__ == "__main__":
    main()
