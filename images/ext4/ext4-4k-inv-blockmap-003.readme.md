# ext4-4k-inv-blockmap-003

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 2048 blocks.

Break of EXT4-INV-BLOCKMAP-003: the triple-indirect table of /cases/EXT4-BLOCKMAP-001/subject (inode 36) is block 2300, filled with 1024 entries that all name block 2300, so its double and single indirect levels lead back to the same block and the map names 2^30 blocks, past e2fsck's block count limit. debugfs walks such a loop without end: the tally follows each listing's chain of map blocks, cuts it at the repeated block (fact ext4:blockmap.repeats, and a note in the dump), and the view's FIEMAP stops at the observer's cap of 65536 extents (errors FS_IOC_FIEMAP: OVER_65536_EXTENTS).
