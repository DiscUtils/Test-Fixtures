# ext4-4k-inv-journal-029

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-029: a one-block transaction written by the debugfs journal writer (descriptor 1, data 2, commit 3), then byte 100 of the data block (journal block 2) changed to 0x5a, so the tag checksum no longer matches. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-JOURNAL-029: a one-block transaction written by the debugfs journal writer (descriptor 1, data 2, commit 3), then byte 100 of the data block (journal block 2) changed to 0x5a, so the tag checksum no longer matches.
