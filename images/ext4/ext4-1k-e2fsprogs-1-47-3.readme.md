# ext4-1k-e2fsprogs-1-47-3

**Facts** (generated from the build log and the tally): a 256 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 8192 blocks.

Older writer: the volume was formatted by mke2fs of e2fsprogs 1.47.3, the last release before the orphan file's default size
changed (EXT4-ORPHAN-031). With 262144 blocks of 1 KiB the 1.47.3 rule gives 262144 / 4096 = 64 blocks (the orphan file, inode
12, is 65536 bytes), where 1.47.4 divides by the block size and gives 256. The 1 KiB block size is what tells the two rules apart
(at 4 KiB both give 64), and the 256 MiB size is the smallest that reaches the second size tier. The view, the dump and the checker
run use the pinned e2fsprogs 1.47.4 and kernel v7.3.
