# ext4-1k-resize-max

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The resize inode of this 1 KiB volume reserves 256 descriptor blocks (blocks 3-258), the cap of block size divided by 4, so with the descriptor block the double-indirect index passes the pointers per block and wraps. mke2fs was asked for the reservation with -E resize set to 2^31 blocks on a volume of one group. It covers the wrapped double-indirect index of inode 7.
