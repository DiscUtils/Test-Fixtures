# ext4-1k-resize-uninit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

A volume of one group grown online to six: the new groups 1, 3 and 5, which hold copies of the superblock and the descriptors, keep BLOCK_UNINIT.
