# ext4-4k-inv-state-010

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, orphan_present, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-STATE-010: the orphan_present ro_compat feature set with 'feature orphan_present' on a volume without orphan_file.
