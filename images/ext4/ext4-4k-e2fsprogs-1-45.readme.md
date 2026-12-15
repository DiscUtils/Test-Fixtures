# ext4-4k-e2fsprogs-1-45

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

A directory of 700 blocks (7500 hard-link names of 255 bytes, more leaf blocks than one index root holds) was built by the driver, then debugfs 1.45.6 linked one more name into it. That release's ext2fs_link does not extend an htree: the directory inode now has no INDEX_FL (flags 0x80000, extents only), so the former index blocks are read as plain directory blocks. The format was made by mke2fs 1.45.6.
