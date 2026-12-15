# ext4-4k-inv-extents-016

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-016: ee_len of the one extent of the directory /cases/EXT4-EXTENTS-002/dir set to 0x8001 (i_block[4] = 0x00008001), an unwritten extent.
