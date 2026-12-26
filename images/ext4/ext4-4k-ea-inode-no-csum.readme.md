# ext4-4k-ea-inode-no-csum

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume has ea_inode but neither metadata_csum nor metadata_csum_seed, so the hash of an EA-inode value is seeded from the UUID. The driver stored an 8192-byte `user.big` value in an EA inode, which the tally shows with the ea_inode flag, matching the case rule.
