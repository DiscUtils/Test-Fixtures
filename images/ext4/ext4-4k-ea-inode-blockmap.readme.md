# ext4-4k-ea-inode-blockmap

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ea_inode, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume has ea_inode but no extent feature, and the driver stored a 5000-byte `user.big` value (above the 3584 bytes kept in the block) in an EA inode. The tally shows that inode with the ea_inode flag and a block map (map kind blocks, no inline data), which is the case rule.
