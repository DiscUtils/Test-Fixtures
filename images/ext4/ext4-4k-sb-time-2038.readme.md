# ext4-4k-sb-time-2038

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Superblock times beyond 2^32 seconds: tune2fs ran with E2FSPROGS_FAKE_TIME=4294967296 and -T 21070101, so the last write time (2106-02-07 06:28:16) and the last check time (2107-01-01) carry a non-zero 2-bit epoch in their _hi bytes, while the creation time (2026) does not. The case has no tally rule; the claim rests on the dumpe2fs times above 2^32.
