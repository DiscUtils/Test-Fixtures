# ext4-4k-no-flex-bg

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A single group of 2048 blocks formatted with flex_bg, mounted once, then cleared of flex_bg by tune2fs on the unmounted image. The superblock still records a nonzero flex group size (raw log 4) and the inode table stays at blocks 34-65, with the flex spacing, inside the group. It is the reader case for a volume without flex_bg whose s_log_groups_per_flex is nonzero.
