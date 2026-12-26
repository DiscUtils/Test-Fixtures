# ext4-4k-journal-visible-file-crash

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, resize_inode, sparse_super; a journal of 1024 blocks.

A dirty journal that is the file /.journal and not inode 8. A reader must take the inode from s_journal_inum before it can replay; one that does not shows the files, names and sizes from before the log.
