# ext4-4k-inv-fastcommit-004-valid-crc

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-FASTCOMMIT-004: fc_tag of the second tag of the one fast commit set to 0x7f7f and that commit's tail crc recomputed, so only the tag value is wrong. The mistake it shows: A program that skips an unknown tag by its length passes the tail crc and shows a tree that misses the removal of 'gone' without saying so. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-FASTCOMMIT-004: fc_tag of the second tag of the one fast commit set to 0x7f7f and that commit's tail crc recomputed, so only the tag value is wrong.
