# ext4-4k-inv-inline-008

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INLINE-008: the rec_len of the last entry c (inode 44, inode table block 36, inode offset 72, so block offset 2816 + 72 = 2888) of the inline directory /cases/EXT4-INLINE-009/subject becomes 252, past the 60-byte region; then the inode checksum is recomputed.
