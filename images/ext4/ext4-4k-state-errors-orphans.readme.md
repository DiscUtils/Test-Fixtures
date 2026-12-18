# ext4-4k-state-errors-orphans

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, sparse_super; a journal of 1024 blocks.

The orphan file holds entries (the tally counts 3 orphans) while the superblock state has ERROR_FS set and orphan_present is on. The error state was written to the image before the mount that held the files open, and the mount kept it. The volume was cut with the journal still to replay (needs_recovery).
