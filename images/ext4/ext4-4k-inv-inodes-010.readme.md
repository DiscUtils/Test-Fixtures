# ext4-4k-inv-inodes-010

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-010: EXT2_IMAGIC_FL ORed into i_flags of inode 11 (0x80000 to 0x82000); the volume has no imagic_inodes feature.
