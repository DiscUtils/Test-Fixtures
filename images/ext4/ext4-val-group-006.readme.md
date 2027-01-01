# ext4-val-group-006

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

meta_bg with s_first_meta_bg above zero: old layout below it, meta_bg layout from it

A wrong reader: A reader that takes the old table for every group looks for the inodes of groups 16 to 31 in the wrong place and gives wrong or no files there, or refuses the volume.

Groups 0 to 15 have their descriptors in block 2, by the old layout. Groups 16 to 31 have theirs in the first block of their own meta group. The folder has files whose inodes lie in groups 16 to 31.
