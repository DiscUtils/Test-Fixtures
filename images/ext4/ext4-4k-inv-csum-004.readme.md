# ext4-4k-inv-csum-004

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, orphan_file, resize_inode, sparse_super; a journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-CSUM-004: s_uuid set to 11111111-1111-1111-1111-111111111111 on a metadata_csum volume without metadata_csum_seed; the other checksums keep the old UUID-derived seed. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-CSUM-004: s_uuid set to 11111111-1111-1111-1111-111111111111 on a metadata_csum volume without metadata_csum_seed; the other checksums keep the old UUID-derived seed.
