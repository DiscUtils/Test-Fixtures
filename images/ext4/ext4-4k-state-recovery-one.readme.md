# ext4-4k-state-recovery-one

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

The smallest journal-needs-recovery state: one directory is made, `sync -f` commits it, and a log-flushing shutdown ends the boot without a checkpoint. The tally finds needs_recovery set and the log holding exactly one descriptor block and one commit block, no revokes and no fast-commit blocks. A replaying reader has a single transaction to apply.
