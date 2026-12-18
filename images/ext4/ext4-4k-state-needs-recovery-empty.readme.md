# ext4-4k-state-needs-recovery-empty

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume was written by the driver and cleanly unmounted, so its journal is empty (`s_start` 0); the needs_recovery feature flag was then set with `debugfs -w -R "feature needs_recovery"` on the unmounted image. The tally holds both facts together (needs_recovery set, journal start 0), so there is no log to replay.
