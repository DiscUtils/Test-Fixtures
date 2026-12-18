# ext4-4k-no-64bit-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The primary superblock was edited with debugfs on the unmounted image: s_blocks_count_hi and s_r_blocks_count_hi are 1 and s_desc_size is 64 (bytes read from the image at 336, 340 and 254 of the superblock), although the 64bit feature is off. s_free_blocks_hi was also set but debugfs rewrote it to 0 at close. The tally has no group descriptor size fact for this volume, because dumpe2fs prints that line only under 64bit.
