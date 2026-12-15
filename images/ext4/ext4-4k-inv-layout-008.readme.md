# ext4-4k-inv-layout-008

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LAYOUT-008: s_inodes_per_group set to 4095 (not a multiple of 8) and s_inodes_count to 4095, so groups x inodes per group still equal the count.
