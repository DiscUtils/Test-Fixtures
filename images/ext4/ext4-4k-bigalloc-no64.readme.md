# ext4-4k-bigalloc-no64

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 64 KiB clusters, 256-byte inodes; features bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A bigalloc volume without the 64bit feature, so its group descriptors are the 32-byte kind (the dump shows no descriptor size) while the cluster ratio is 16. The single group holds 32768 clusters (524288 blocks per group) in an image of 2048 blocks, and the volume holds no files beyond the case folder.
