# ext4-4k-inv-journal-016-range

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-016: a volume with a dirty journal whose superblock names journal inode 0x7fffffff, far past s_inodes_count. The mistake it shows: A program without a range check on s_journal_inum reads past the descriptor table or the volume in place of refusing. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A dirty volume whose superblock names a journal inode far past the last inode. The mount is refused, with noload too.
