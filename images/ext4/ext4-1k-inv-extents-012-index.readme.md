# ext4-1k-inv-extents-012-index

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-012 in an index node: ei_block of the third root index entry of a depth-1 tree set to the second's (168). A binary search over the unchecked index goes into the third leaf and shows file blocks 168 to 335 as a hole.
