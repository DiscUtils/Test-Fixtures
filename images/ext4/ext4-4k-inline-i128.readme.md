# ext4-4k-inline-i128

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

mkfs refuses inline_data with 128-byte inodes, so the volume was formatted without it and the feature was set afterwards with debugfs on the unmounted image. Its files (20 and 5000 bytes, a directory) were written before the edit and none is inline. The tally holds the inline_data feature together with an inode size of 128, which leaves no room for a system.data attribute.
