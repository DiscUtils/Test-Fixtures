# ext4-4k-inv-journal-002

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-JOURNAL-002: the journal superblock's s_blocksize (bytes 12-15) set to 0x55555555 on a journal without checksums.
