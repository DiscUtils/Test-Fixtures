# ext4-1k-bigalloc-meta-bg

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 1 KiB blocks, 16 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

With 1 KiB blocks s_first_data_block is 0 even under bigalloc, so the superblock sits in block 1 and group descriptor 0 in block 2, one block later than meta_bg's usual layout puts it. The volume is a single group. It exists to check that a reader finds descriptor 0 there.
