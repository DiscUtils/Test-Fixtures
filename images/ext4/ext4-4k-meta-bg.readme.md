# ext4-4k-meta-bg

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

The volume is made with meta_bg, flex_bg, sparse_super and 64-byte descriptors at 256 blocks per group, so its 64 groups fill exactly one metablock group (64 descriptors per block). The descriptor block sits at the start of group 0, group 1 (after its backup superblock) and group 63, which has no backup superblock. No file data is written: the cases are volume states.
