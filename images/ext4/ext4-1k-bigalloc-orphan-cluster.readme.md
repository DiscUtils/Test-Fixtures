# ext4-1k-bigalloc-orphan-cluster

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 1 KiB blocks, 64 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

bigalloc with clusters of 64 blocks: the default orphan file of 32 blocks is rounded up to one whole cluster.
