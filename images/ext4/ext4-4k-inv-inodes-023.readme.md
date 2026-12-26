# ext4-4k-inv-inodes-023

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-023: block 2 of group 0's inode table (inodes 17 to 24: 128-byte inodes, 8 per 1 KiB block; they are files of the case folder) filled with 0x55 by zap_block; the inode checksums are left stale.
