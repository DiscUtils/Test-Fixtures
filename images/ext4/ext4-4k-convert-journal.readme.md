# ext4-4k-convert-journal

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume whose journal has no superblock backup: after mkfs, debugfs set s_jnl_backup_type and all 17 s_jnl_blocks words to zero while has_journal stays set and the journal is still inode 8 (the dump prints no "Journal backup" line). It is a field-edit stand-in for the state a journal added by tune2fs -j leaves on a mounted volume, which no build step here can run. The visible /.journal file case is not made here.
