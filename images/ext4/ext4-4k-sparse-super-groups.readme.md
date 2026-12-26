# ext4-4k-sparse-super-groups

**Facts** (generated from the build log and the tally): a 52 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

52 groups of 256 blocks with sparse_super and without meta_bg: copies of the superblock and of the descriptor table are in groups 1, 3, 5, 7, 9, 25, 27 and 49 only. The superblock leaves the metadata overhead to the reader (s_overhead_clusters 0).
