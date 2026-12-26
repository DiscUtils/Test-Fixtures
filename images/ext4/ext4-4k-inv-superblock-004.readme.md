# ext4-4k-inv-superblock-004

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, FEATURE_R31, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-SUPERBLOCK-004: s_feature_ro_compat 0x0000046b ORed with bit 31, to 0x8000046b.
