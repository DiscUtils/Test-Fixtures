# ext4-4k-inv-journal-004-fc-blocks

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-004: A dirty fast_commit volume without journal checksum whose journal superblock has s_num_fc_blks larger than s_maxlen. The mistake it shows: computing s_maxlen minus s_num_fc_blks unchecked underflows: negative positions, a crash or an endless read. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A dirty fast_commit volume without journal checksum whose journal superblock has s_num_fc_blks larger than s_maxlen.
