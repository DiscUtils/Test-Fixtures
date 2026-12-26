# ext4-4k-state-orphan-list-2

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, sparse_super; a journal of 1024 blocks.

A volume crashed with one open unlinked file (so s_last_orphan was set), then given a debugfs journal replay and a tune2fs label change. dumpe2fs shows needs_recovery clear and "First orphan inode: 14" in both the primary superblock and the backup in group 1 (block 256, state "not clean" there), so the backup copy still carries the orphan chain head. The orphan inode itself is still on the volume.
