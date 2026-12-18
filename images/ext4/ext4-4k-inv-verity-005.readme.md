# ext4-4k-inv-verity-005

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

Break of EXT4-INV-VERITY-005: the descriptor size trailer of inode 29 (file block 17 byte 4092, 256 before) set to 16385 (bytes 01 40 00 00), above the 16384 maximum.
