# ext4-4k-inv-state-009

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-STATE-009: ob_magic (4 bytes at byte 4088) of logical block 0 of the orphan file (inode 12) zeroed with zap_block -f. The mistake it shows: A strict reader that does not check the magic of the orphan file's blocks opens the volume without a word of the fault. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-STATE-009: ob_magic (4 bytes at byte 4088) of logical block 0 of the orphan file (inode 12) zeroed with zap_block -f.
