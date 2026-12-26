# ext4-1k-i128-minipg

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Smallest inode layout the 1 KiB, 128-byte-inode class allows: the tally shows 8 inodes per group, one inode-table block per group and 128 inodes in all (16 groups of 1024 blocks), so the per-group inode bitmap and table are one block each. Two empty case folders sit under /cases; no files are made.
