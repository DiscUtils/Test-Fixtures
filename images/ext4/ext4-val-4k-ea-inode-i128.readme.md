# ext4-val-4k-ea-inode-i128

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

With 128-byte inodes there is no in-inode attribute area, so every `user.` attribute entry sits in the external xattr block, and the values (3800 to 5000 bytes) went to EA inodes; the tally shows xattr entries with an EA inode, the xattr block, and inodes flagged ea_inode. The subject of EXT4-VAL-XATTR-018 carries eight attributes of about 4100 bytes so that at least one value hash is likely to be 0x80000000 or more; the stored i_atime was not checked.
