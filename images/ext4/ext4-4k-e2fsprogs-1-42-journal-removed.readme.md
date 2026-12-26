# ext4-4k-e2fsprogs-1-42-journal-removed

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super, uninit_bg; no journal.

Older writer: formatted by mke2fs of e2fsprogs 1.42.4, whose tune2fs then removed the journal (`tune2fs -O ^has_journal`). That
release clears s_journal_inum and the first 128 bytes of inode 8 but leaves s_jnl_blocks and s_jnl_backup_type (1, inode blocks)
describing the removed journal (EXT4-CONVERT-007); the current tune2fs clears them. The view, dump and checker run use the pinned
e2fsprogs 1.47.4 and kernel v7.3.
