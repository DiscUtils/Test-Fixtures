# ext4-1k-meta-bg-equal

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 4096 blocks.

The largest `s_first_meta_bg` that is allowed: 1, the number of descriptor blocks of its 8 groups. The meta_bg feature is on, yet every group has its descriptor in the classic table behind the superblock. Linux refuses the field only when it is above that number. A reader that also refuses it when it is equal opens nothing here.
