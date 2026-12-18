# ext4-4k-inv-superblock-009

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, lazy_bg, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-SUPERBLOCK-009: s_feature_compat 0x0000103c ORed with lazy_bg 0x40, to 0x0000107c.
