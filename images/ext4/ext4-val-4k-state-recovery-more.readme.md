# ext4-val-4k-state-recovery-more

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, resize_inode, sparse_super; a journal of 1024 blocks.

Journaled volume without orphan_file, 4 MiB journal, cut by EXT4_IOC_SHUTDOWN after a log flush, with committed transactions not checkpointed: stale superblock free counts, a log that has wrapped past its end, a block revoked and logged again, the superblock block logged by an orphan add.
