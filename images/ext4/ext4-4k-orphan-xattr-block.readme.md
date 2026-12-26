# ext4-4k-orphan-xattr-block

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, resize_inode, sparse_super; a journal of 1024 blocks.

A volume cut while a deleted file was open: the orphan inode still names its attribute block and its three data blocks. 128-byte inodes, no orphan file.
