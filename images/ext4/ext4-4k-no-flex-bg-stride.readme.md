# ext4-4k-no-flex-bg-stride

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A volume without flex_bg formatted with a RAID stride of 4 and 256-block groups, so it has many groups and the bitmaps and inode table of each sit at a stride-dependent offset inside the group instead of one fixed offset. The tally confirms flex_bg is absent, the stride is above zero and there are at least two groups.
