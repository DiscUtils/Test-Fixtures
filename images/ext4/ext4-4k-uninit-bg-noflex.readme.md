# ext4-4k-uninit-bg-noflex

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

A volume with uninit_bg (group descriptor checksums without metadata_csum) and without flex_bg, grown online by the driver from 8 groups of 1 MiB to 16. The groups mke2fs made are ITABLE_ZEROED; the kernel's groups 8 to 14 are INODE_UNINIT and BLOCK_UNINIT without ITABLE_ZEROED, and the last group 15 is INODE_UNINIT only. A reader has to compute the bitmaps of the BLOCK_UNINIT groups itself.
