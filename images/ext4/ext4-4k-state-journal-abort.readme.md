# ext4-4k-state-journal-abort

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A volume whose journal the driver aborted at run time: a directory block was damaged on the host (first entry rec_len 0x2000, checksum left stale), and a mount with errors=remount-ro then listed it. dumpe2fs shows "Journal errno: -74" (EBADMSG, the checksum error) and the state "clean with errors". The power was cut right after the abort, so needs_recovery is still set.
