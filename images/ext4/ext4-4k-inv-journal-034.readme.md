# ext4-4k-inv-journal-034

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-034: a one-block transaction written by the debugfs journal writer without -c (descriptor in journal block 1), then the first tag's t_blocknr (bytes 12-15) set to 2048 = s_blocks_count (0xffffffff made e2fsck hang in the build's observe step). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-JOURNAL-034: a one-block transaction written by the debugfs journal writer without -c (descriptor in journal block 1), then the first tag's t_blocknr (bytes 12-15) set to 0xffffffff.
