# ext4-4k-inv-state-004

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

Break of EXT4-INV-STATE-004: ee_start_lo of the first extent of the orphan inode 18 (links 0, s_last_orphan 18, owns one block) set to 257 = s_blocks_count 256 + 1 (i_block[5]).
