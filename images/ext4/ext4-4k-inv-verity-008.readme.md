# ext4-4k-inv-verity-008

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

Break of EXT4-INV-VERITY-008: on inode 36 (/cases/EXT4-VERITY-009/subject, 20480 bytes, Merkle block 1024: data extent [0,5), tree at file block 16, descriptor at 17) the descriptor data_size set to 2^38 (bytes 9 and 12 of file block 17), i_size set to 2^38 and the second extent's ee_block (i_block[6]) moved to 2^26 so the descriptor stays past i_size.
