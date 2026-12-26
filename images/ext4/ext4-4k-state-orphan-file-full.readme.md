# ext4-4k-state-orphan-file-full

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, sparse_super; a journal of 1024 blocks.

The orphan file is made one 4 KiB block (inode 12), which holds 1022 entries, and 1100 empty files were then held open and unlinked, so more orphans exist than the orphan file can record. The tally finds s_last_orphan set (inode 1114) beside the orphan file, the state in which the kernel puts the overflow on the old orphan list; the tally's orphan count is 1100. The journal was checkpointed before the power cut and the volume was never unmounted.
