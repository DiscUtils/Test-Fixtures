# ext4-val-4k-casefold-nofallback

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume formatted without casefold, then turned into a casefold volume by the driver's EXT4_IOC_SET_TUNE_SB_PARAM ioctl, which set s_encoding_flags to 2 (the no-compat-fallback bit) while enabling the feature. The tally reads encoding_flags 2 with the utf8-12.1 encoding. It has no casefolded directories.
