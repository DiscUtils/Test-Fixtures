# ext4-4k-inv-journal-027

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-027: a one-block transaction written by the debugfs journal writer (descriptor in journal block 1, data 2, commit 3), then the descriptor's tail checksum (journal block 1, bytes 4092-4095) overwritten with 0x5a5a5a5a. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-JOURNAL-027: a one-block transaction written by the debugfs journal writer (descriptor in journal block 1, data 2, commit 3), then the descriptor's tail checksum (journal block 1, bytes 4092-4095) overwritten with 0x5a5a5a5a.
