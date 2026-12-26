# ext4-4k-journal-errno-dirty

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, resize_inode, sparse_super; a journal of 1024 blocks.

A dirty journal with s_errno set, over a home superblock with an error record that the logged superblock lacks. The log is replayed and the error record kept.
