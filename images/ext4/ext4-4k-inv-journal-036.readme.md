# ext4-4k-inv-journal-036

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-036: log blocks 1 to 1023 of a 1024-block journal are all revoke blocks of the transaction that s_start and s_sequence name, so a scan of the log finds no end. The mistake it shows: A program that walks the log as jbd2 does goes round for ever and never finishes opening the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A dirty journal whose every log block is a revoke block of the expected sequence, so the log has no end. Do not mount it without noload: v7.3 and e2fsck do not come back.
