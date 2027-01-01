# ext4-val-dir-024

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Block 0 of a folder of several blocks, the one that holds '.' and '..', is not mapped: a hole inside the size of the folder. The blocks behind it hold 400 names.

A wrong reader: A reader that ends the folder at the hole, or takes it for an error, shows an empty folder and loses the 400 names behind it.

Linux skips the hole when it lists the folder (fs/ext4/dir.c ext4_readdir goes on with the next block) and gives all 400 names; every file opens.
