# ext4-4k-journal-removed-recover

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, resize_inode, sparse_super; no journal.

Made without `orphan_file` so that removing the journal leaves no second inconsistency: after a clean unmount `tune2fs -O ^has_journal` removed the journal, then a host `debugfs -w -R "feature needs_recovery"` set the RECOVER flag. This is the field-edit route; the log was not actually left unreplayed by a crash and the `tune2fs -f -f` route was not run. The tally finds `has_journal` clear and `needs_recovery` set.
