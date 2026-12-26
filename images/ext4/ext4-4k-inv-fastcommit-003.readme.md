# ext4-4k-inv-fastcommit-003

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-FASTCOMMIT-003: fc_len of the first ADD_RANGE tag after HEAD (block 1025, tag at offset 12, fc_len at 14) set to 0; the tail crc is left stale. Block numbers are journal logical blocks of inode 8 read from the parent image (fast commit area blocks 1025-1038, s_maxlen 1040, 16 area blocks). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-FASTCOMMIT-003: fc_len of the first ADD_RANGE tag after HEAD (block 1025, tag at offset 12, fc_len at 14) set to 0; the tail crc is left stale. Block numbers are journal logical blocks of inode 8 read from the parent image (fast commit area blocks 1025-1038, s_maxlen 1040, 16 area blocks).
