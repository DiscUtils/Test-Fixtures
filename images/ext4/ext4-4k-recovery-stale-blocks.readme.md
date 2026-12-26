# ext4-4k-recovery-stale-blocks

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The journal (checksum v3, `s_start` 1, `s_sequence` 7) holds two consecutive committed, unreplayed transactions, sequences 7 (journal blocks 1 to 3) and 8 (blocks 4 to 6). A third transaction was written by debugfs after them (descriptor at block 7, commit at block 9, sequence 9), and the descriptor's h_sequence was then set to 7, the first transaction's id, with its tail checksum left as it was. The log scan stops at block 7 (logdump: "Found sequence 7 (not 9) at block 7: end of journal"), the commit block at block 9 stays behind it.
