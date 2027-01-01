# ext4-grd-dir-017

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-GRD-DIR-017: the rec_len of the last entry b (block offset 40) of a 4 KiB directory block becomes 8192, past the block end.
