# Causes of damage in `xfs`

One row per state that a known cause leaves; a record's `cause.key` names it, and `kind` is the letter of case-rules B. The state is what is on the disk after it, whole sectors
with stale checksums and counts.

| Key | Kind | Cause | Written | Not written | Source |
|---|---|---|---|---|---|
| `features2-pair` | d | the superblock is written with `sb_features2` and its copy `sb_bad_features2` (a version 4 volume) | one of the two words | the other word | `linux:fs/xfs/libxfs/xfs_sb.c:1041 xfs_sb_to_disk` |
| `node-hash-behind-child` | d | a directory block is changed on a version 4 volume (no checksums) and the hash in the node above is not brought up to date | the child block with its new last hash | the copy of that hash in the node entry | `linux:fs/xfs/libxfs/xfs_da_btree.c:650 xfs_da3_fixhashpath` |
| `stale-inode-cluster` | b | a write of an inode cluster block is lost | the older inodes, which still map blocks that were freed and reused | the newer inode of the file | `linux:fs/xfs/libxfs/xfs_dir2_block.c:58 xfs_dir3_block_verify` |
| `reused-block-stale` | b | a block is freed and reused by another inode and the write of its new content is lost | an older block of another owner, at this address, with the block number of the place and a right checksum | the new content of the block, with its own owner | `linux:fs/xfs/libxfs/xfs_da_btree.c:209 xfs_da3_blkinfo_verify` |
| `zeroed-log-sector` | b | the first sector of the log is lost or zeroed | everything after the first 512 bytes of the log | the first sector | `linux:fs/xfs/xfs_log_recover.c:525 xlog_find_zeroed` |
| `grow-before-copies` | a | a grow of the volume is interrupted after its transaction and before the copies of the superblock are written | the first superblock and the new group | the copies of the superblock, which hold the old size | `linux:fs/xfs/xfs_fsops.c:331 xfs_growfs_data` |
| `foreign-log-disk` | b | the separate log disk of another volume is used in the place of this volume's | both volumes in full, each by itself | this volume's own log | `linux:fs/xfs/xfs_log_recover.c:246 xlog_header_check_mount` |
| `realtime-disk-lost` | b | the realtime disk of the set is lost | the data disk | the realtime disk | `linux:fs/xfs/xfs_rtalloc.c:1591 xfs_rtmount_init` |
| `image-cut-short` | c | an image or a copy of a disk ends early | everything before the end | everything behind it, which the superblock still counts | `linux:fs/xfs/xfs_mount.c:410 xfs_check_sizes` |
| `repair-interrupted` | a | `xfs_repair` stops after its first write and before its end | the first superblock with NEEDSREPAIR set, and any part of the repair | the rest of the repair, and the superblock with the flag cleared | `xfsprogs-dev:repair/xfs_repair.c:966 force_needsrepair` |
| `mkfs-interrupted` | a | `mkfs.xfs` stops before its last write | the first superblock with `sb_inprogress` 1, and any part of the new volume | the rest of the volume, and the superblock with `sb_inprogress` 0 | `xfsprogs-dev:mkfs/xfs_mkfs.c:6514` |
