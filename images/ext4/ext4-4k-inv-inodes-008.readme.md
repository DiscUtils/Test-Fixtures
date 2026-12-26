# ext4-4k-inv-inodes-008

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-008: i_block[0] of the bad blocks inode 1 set to 34, the inode table block of group 0 (read from the parent's dumpe2fs), so the table block holding inode 1 is listed as bad.
