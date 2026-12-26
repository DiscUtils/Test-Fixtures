# ext4-4k-inv-dir-016

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-016: in a multi-block directory whose index flag is cleared (so it is linear), the rec_len of the first entry of logical block 1 becomes 0.
