# ext4-4k-inv-htree-023

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-HTREE-023: the rec_len of the dot-dot fake dirent of the dx_root (block offset 16) goes from 4084 to 4080, so the entry ends 4 bytes before the block end.
