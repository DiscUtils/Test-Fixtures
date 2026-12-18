# ext4-4k-recovery-bad-first

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The journal has needs_recovery set, `s_start` 1 and `s_sequence` 7. One transaction was written by debugfs journal commands (descriptor at journal block 1, commit at block 3), then the four magic bytes of journal block 1 were zeroed. logdump reports "No magic number at block 1: end of journal", so the first log block is invalid and nothing is replayable. Only the magic variant is made here, not the wrong-sequence one.
