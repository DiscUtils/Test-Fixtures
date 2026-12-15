# ext4-4k-inv-dir-005

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-005: the rec_len of the dot entry (block offset 4) of an empty directory becomes 4096, the block size, so the dot-dot entry lies inside it.
