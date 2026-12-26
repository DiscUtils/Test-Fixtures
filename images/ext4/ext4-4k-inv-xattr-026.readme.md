# ext4-4k-inv-xattr-026

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-026: the inline_data feature set in the superblock and i_flags of EA inode 24 set to 0x10200000 (EXT4_INLINE_DATA_FL and EXT4_EA_INODE_FL).
