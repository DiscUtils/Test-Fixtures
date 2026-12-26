# ext4-4k-inv-journal-003

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-003: the journal superblock's h_blocktype (bytes 4-7) set to 7 on the version 1 journal (was 3). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-JOURNAL-003: the journal superblock's h_blocktype (bytes 4-7) set to 7 on the version 1 journal (was 3).
