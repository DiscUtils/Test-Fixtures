# ext4-4k-casefold-strict

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A casefold volume with the utf8-12.1 encoding whose s_encoding_flags is 1 (the strict bit), made by mkfs with encoding_flags=strict. The superblock bytes at offset 636 read s_encoding 1 and s_encoding_flags 1. The volume has no casefolded directories; it exists to show the strict flag alone.
