# ext4-4k-groups-backup-mount

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

The volume was mounted read-write from its first backup superblock (-o sb=1024, group 1 of 256-block groups) and a file was created, so the backup superblock now differs from the primary: dumpe2fs of the backup (block 256) shows a mount count of 2, a last mount time and 2929 free blocks, the primary the format-time values and 2931. The backup also reads as not clean, and the mount made the kernel warn about an unchecked filesystem (kernel_warnings_expected). The case has no tally rule.
