# ext4-val-inline-012

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

the inline_data feature is cleared from s_feature_incompat of a volume holding inline files.

A wrong reader: A reader that trusts the inline_data feature bit, not the inode flag, takes the inline bytes in i_block for block pointers and returns wrong data or fails the file.

The inodes say by their own flag that they hold their data, and Linux goes by that flag: all files are read. e2fsck turns the feature on.
