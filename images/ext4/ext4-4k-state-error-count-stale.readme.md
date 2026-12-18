# ext4-4k-state-error-count-stale

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A cleanly made volume whose superblock was edited on the unmounted image to hold s_error_count 1 while the state stays "clean" (ERROR_FS clear). It stands for the counter an old e2fsck left behind after clearing the state but not the error record; the dump shows FS Error count 1 and no first or last error fields.
