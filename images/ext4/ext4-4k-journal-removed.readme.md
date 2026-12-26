# ext4-4k-journal-removed

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; no journal.

A volume whose internal journal was removed by tune2fs -O ^has_journal after a clean unmount. Inode 8 is zeroed (type bad, mode 0, size 0) and no longer a journal, s_journal_inum and s_jnl_blocks are zero, while s_jnl_backup_type still reads "inode blocks" and the orphan_file feature and its inode 12 are kept.
