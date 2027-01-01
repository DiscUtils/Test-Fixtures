# ext4-val-group-005

**Facts** (generated from the build log and the tally): a 128 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 4096 blocks.

Volume with meta_bg and flex_bg, 64-byte group descriptors and 128 groups of 256 blocks: two metablock groups, so the second descriptor block sits at the start of group 64 and not behind the first one.
