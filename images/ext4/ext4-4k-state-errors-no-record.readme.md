# ext4-4k-state-errors-no-record

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A default volume whose superblock state reads "clean with errors" (ERROR_FS set beside VALID_FS) although no error was ever recorded: tune2fs -E force_fsck set the bit on the unmounted image. The dump shows no FS Error count line and no first or last error fields, so a reader must treat the bit as a request for a check, not as an error record.
