# ext4-4k-no-extra-isize

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The extra_isize feature was cleared with tune2fs after a default format, which leaves s_min_extra_isize and s_want_extra_isize at 32 although the feature is off (held by the tally: the feature is absent and the desired size is above zero). A reader must ignore both fields here.
