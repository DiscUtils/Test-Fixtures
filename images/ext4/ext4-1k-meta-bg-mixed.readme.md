# ext4-1k-meta-bg-mixed

**Facts** (generated from the build log and the tally): a 12 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

meta_bg with s_first_meta_bg 2 and 48 groups, three descriptor blocks: two at the classic place, the third in the meta_bg layout; files whose inodes lie in groups of all three.
