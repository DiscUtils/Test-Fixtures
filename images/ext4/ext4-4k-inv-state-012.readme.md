# ext4-4k-inv-state-012

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-STATE-012: slot 0 of orphan file block 0 (physical block 103, inode 12) set to 1114, the s_last_orphan head, with ob_checksum recomputed (crc32c over the inode seed of inode 12 generation 0, the le64 block number and the first 4088 bytes; the formula reproduces the stored checksum of the unedited block, numbers read from the parent's stats and stat).
