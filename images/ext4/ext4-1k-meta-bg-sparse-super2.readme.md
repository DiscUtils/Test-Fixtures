# ext4-1k-meta-bg-sparse-super2

**Facts** (generated from the build log and the tally): a 8449 KiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super2; a journal of 1024 blocks.

meta_bg together with sparse_super2: whether a meta group's first block is a backup superblock or the descriptor block follows s_backup_bgs, not the powers rule. Files have inodes in groups 16 to 32, so a reader that places either descriptor block wrongly loses them.
