# ext4-4k-groups-edit

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A metadata_csum volume of 256-block groups where the backup superblock at block 256 (group 1) had its last four bytes (s_checksum) overwritten with 0xa5 by a host debugfs step, checked in the raw image. The primary superblock and its checksum are untouched, and the backup's magic is intact. Case EXT4-CSUM-027 has no tally rule, so its claim rests on that byte check. The format needed meta_bg, which mke2fs chose itself for this many groups.
