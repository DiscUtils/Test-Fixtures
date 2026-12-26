# ext4-4k-inv-journal-009

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-JOURNAL-009: bit 3 (checksum v2) flipped on in s_feature_incompat (bit 347 of journal block 0) of the checksum v3 journal, checksum left stale. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-JOURNAL-009: bit 3 (checksum v2) flipped on in s_feature_incompat (bit 347 of journal block 0) of the checksum v3 journal, checksum left stale.
