# ext4-4k-state-journal-abort-early

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume was written by the driver (mounted errors=remount-ro) and cleanly unmounted, then the journal superblock's s_errno (bytes 32 to 35 of journal block 0) was set to -5 by debugfs on the unmounted image. dumpe2fs shows "Journal errno: -5" with the journal empty (start 0) while the main superblock state is "clean" (valid, no error flag). The volume has no metadata_csum, so the journal superblock carries no checksum to recompute. The real abort is not made, only its on-disk result by a field edit, and only the -5 value.
