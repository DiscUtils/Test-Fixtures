# ext4-4k-journal-content-crash

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

The log holds content, not only metadata: a slow symlink target, a 5000-byte attribute value in an EA inode and the data of a journal-data file, whose home blocks are zeros or old. A reader that applies the log only to inodes and folders returns wrong content.
