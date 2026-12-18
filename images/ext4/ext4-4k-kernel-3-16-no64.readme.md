# ext4-4k-kernel-3-16-no64

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: as ext4-4k-kernel-3-16 but without 64bit: the v3.16 kernel's checksum v2 journal has no 64BIT feature and its
descriptor tags are 10 bytes (EXT4-JOURNAL-020).
