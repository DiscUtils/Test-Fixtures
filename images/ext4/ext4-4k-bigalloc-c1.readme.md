# ext4-4k-bigalloc-c1

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 4 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A bigalloc volume whose cluster size equals the block size (4096 bytes, a ratio of 1), so clusters and blocks are numbered alike: 32768 clusters per group against 32768 blocks per group. The volume holds no files beyond the case folder.
