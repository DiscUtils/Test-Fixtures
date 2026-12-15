# ext4-4k-casefold-badflags

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A casefold volume made without metadata_csum (so the superblock has no checksum) whose primary superblock was edited on the host so s_encoding_flags reads 0x0004, a bit outside the two defined ones. The superblock bytes at offset 636 read s_encoding 1 and s_encoding_flags 4.
