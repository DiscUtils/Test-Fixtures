# ext4-4k-inv-extents-009

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-009: ee_block of the one-block root extent of /cases/EXT4-EXTENTS-024/subject (logical block 0xFFFFFFFE) set to 0xFFFFFFFF (i_block[3]), so ee_block plus the length wraps.
