# ext4-4k-inv-mmp-005

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-MMP-005: the MMP block 1066 (s_mmp_block from the parent dump) freed in the block bitmap while the superblock still names it.
