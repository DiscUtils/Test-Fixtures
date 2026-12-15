# ext4-4k-recovery-stale-tx

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The checksum v3 journal holds two committed, unreplayed transactions written by debugfs journal commands: sequence 7 (journal blocks 1 to 3) and sequence 8 (blocks 4 to 6), `s_start` 1. In the second commit block (block 6) the eight commit-time bytes (48 to 55) were zeroed while h_chksum[0] was left, so its commit time is older than the first transaction's (non-zero) and its checksum fails both over the whole block and over the header alone (checked with a script on the image). The first transaction's commit block checksum is valid.
