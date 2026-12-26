# ext4-4k-resize-max

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The resize inode of this 4 KiB volume reserves 1024 group descriptor blocks, the largest value (block size divided by 4) mke2fs accepts, though the volume has one group. mke2fs was asked for it with -E resize set to 2^33 blocks, and the dump shows the reserved blocks at 2-1025. It covers the upper bound of s_reserved_gdt_blocks.
