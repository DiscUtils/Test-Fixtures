# ext4-4k-state-orphan-present-empty

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

The volume was mounted read-write, a case folder was made and committed with a full sync, and the VM was powered off without an unmount. The tally shows orphan_present set with no s_last_orphan inode and no orphans, so every orphan file slot is zero.
