# ext4-4k-inv-dir-003

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-003: the rec_len of the dot-dot entry (the last entry, block offset 16) of an empty directory goes from 4084 to 4080, so the entries end 4 bytes before the block end.
