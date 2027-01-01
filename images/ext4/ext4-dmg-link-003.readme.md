# ext4-dmg-link-003

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Regular file named by more than 65535 directory entries: i_links_count holds the entry count modulo 65536 (0 for exactly 65536 names), the wrap of the unchecked u16 increment in mke2fs -d

A wrong reader: A reader drops some or all of the 65536 names from the folder lists, stops the walk or refuses the whole volume because of this one inode, or returns an empty file or other bytes than the 4096 written ones without an error.

The file has 65536 names and the link count 0, since 16 bits hold no more than 65535. Linux takes an inode with the count 0 for a deleted one and gives EUCLEAN at every name. A lenient reader opens the file by any of its names.
