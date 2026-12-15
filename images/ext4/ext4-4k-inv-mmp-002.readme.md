# ext4-4k-inv-mmp-002

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-MMP-002: the MMP block's mmp_magic set to 0x12345678 with set_mmp_value (checksum recomputed).
