# ext4-4k-quota-hide-int

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

State of an interrupted hide_quota, made with debugfs on a quota volume: inode 20 is a copy of the hidden quota inode 3 (both map blocks 1066-1067, size 6144), it is linked in the root directory as aquota.user, and the superblock's user quota inode now reads 20 while inode 3 is untouched. Checked with a scratch debugfs stat, ex and ls, as the case has no tally rule. The group quota inode stays 4, and the free inode counts in the group descriptor are stale by one.
