# ext4-4k-inv-journal-004

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 0 blocks.

Break of EXT4-INV-JOURNAL-004: the journal superblock's s_maxlen (bytes 16-19) set to 0 on a journal without checksums.
