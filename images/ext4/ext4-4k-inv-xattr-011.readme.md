# ext4-4k-inv-xattr-011

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-011: EXT4_EA_INODE_FL cleared from EA inode 24 (flags 0x280000 to 0x80000); the owners 26, 27 and 28 keep naming it.
