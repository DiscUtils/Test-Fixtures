# ext4-4k-recovery-bad-commit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-JOURNAL-077: Commit block whose checksum is bad in a journal without ASYNC_COMMIT: recovery stops at that transaction, records it as failed and the journal is reported co. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume has no metadata_csum and its journal has the version 1 checksum feature (journal_checksum) without async commit. One committed, unreplayed transaction (sequence 7: descriptor at journal block 1, one data block, commit block at 3, `s_start` 1) was written by debugfs journal commands, then the commit block's crc32 word (bytes 16 to 19) was overwritten with 0x5A5A5A5A. The checksum type (1) and size (4) bytes of the commit block are unchanged, so the stored checksum is a real but wrong value.
