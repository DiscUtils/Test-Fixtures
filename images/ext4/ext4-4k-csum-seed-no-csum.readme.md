# ext4-4k-csum-seed-no-csum

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume made without metadata_csum on which the metadata_csum_seed bit (INCOMPAT 0x2000) was then set by a debugfs feature edit, since mkfs drops it without metadata_csum and tune2fs refuses it. s_checksum_seed is 0 (checked in the superblock), and no metadata checksum is in use. The kernel-written variants with a non-zero seed are not made here.
