# ext4-4k-inv-dir-009

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-009: the inode number of the dot-dot entry (block offset 12) of a subdirectory of /cases/EXT4-INV-DIR-009 becomes 11 (lost+found), a directory that is not its parent.
