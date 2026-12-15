# ext4-4k-read-only

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, read-only, resize_inode, sparse_super; a journal of 1024 blocks.

The read-only ro_compat feature (0x1000) was set with tune2fs on an otherwise default volume, which asks a reader to treat the volume as read-only. The tally holds the feature flag.
