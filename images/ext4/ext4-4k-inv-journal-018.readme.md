# ext4-4k-inv-journal-018

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-018: i_block[0] of the block-mapped journal inode 8 set to 0x7fffffff (outside the volume); jnl_backup_type cleared so the backup does not restore it. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-JOURNAL-018: i_block[0] of the block-mapped journal inode 8 set to 0x7fffffff (outside the volume); jnl_backup_type cleared so the backup does not restore it.
