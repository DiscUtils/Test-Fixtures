# ext4-4k-inv-links-007

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LINKS-007: the three names (d1/a, d1/b, d2/c) of a file with i_links_count 3 are unlinked, leaving the inode attached to no directory.
