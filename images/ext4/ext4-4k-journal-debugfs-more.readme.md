# ext4-4k-journal-debugfs-more

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Journal without checksums (^metadata_csum, ^64bit) holding five transactions written by debugfs and edited byte by byte: a descriptor whose later tags carry a UUID, revoke blocks whose r_count leaves a partial record or is below the header, a commit-only transaction, and after it a zero block and a commit block the scan never reaches. Needs recovery.
