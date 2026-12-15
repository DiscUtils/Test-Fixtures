# ext4-4k-inv-xattr-025

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-025: i_file_acl of EA inode 24 (the value of user.big of owners 26, 27, 28) set to block 100, a non-zero block number (the second form of the rule; the block is not an xattr block, so EXT4-INV-XATTR-020 also breaks).
