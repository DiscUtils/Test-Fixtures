# ext4-4k-bigalloc-c32

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 128 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A bigalloc volume whose cluster is 32 blocks, twice the default of 16, passed explicitly with -C. The single group holds 32768 clusters (1048576 blocks per group) although the image has 4096 blocks, and the volume holds no files beyond the case folder.
