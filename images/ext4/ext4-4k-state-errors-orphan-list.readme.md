# ext4-4k-state-errors-orphan-list

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, sparse_super; a journal of 1024 blocks.

The orphan list (no orphan_file) holds exactly one inode, s_last_orphan 14, while the superblock state has ERROR_FS set. The error state was written to the image before the mount that held the file open, and the mount kept it. The volume was cut with the journal still to replay (needs_recovery).
