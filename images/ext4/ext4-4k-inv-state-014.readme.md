# ext4-4k-inv-state-014

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-STATE-014: ee_block of the orphan file's extent (inode 12, one extent at logical 0-31) set to 1 (i_block[3]), leaving logical block 0 a hole.
