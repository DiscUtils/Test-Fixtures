# ext4-4k-inv-dir-004-journal-inode

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A directory entry names inode 8, the journal. A reader without the lower bound on inode numbers shows the journal as a user file.
