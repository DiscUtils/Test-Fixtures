# ext4-val-group-034

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

the extent bit (incompat 0x40) cleared on a 64bit volume (debugfs feature ^extent).

A wrong reader: A reader that decides extents by the incompat extent bit, not by each inode's EXTENTS_FL, reads the extent trees of these files as block maps and returns wrong data or fails them.

Every inode says by its own flag that it has an extent tree, and Linux goes by that flag: all files are read. e2fsck turns the feature on.
