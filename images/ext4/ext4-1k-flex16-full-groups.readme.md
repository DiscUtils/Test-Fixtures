# ext4-1k-flex16-full-groups

**Facts** (generated from the build log and the tally): a 131073 KiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

1 KiB blocks, 8192-block groups, flex_bg of 16 and 8192 inodes per group on 131073 blocks: every group full (no padding bits after the last group) and flex_bg inode tables that run across group boundaries.
