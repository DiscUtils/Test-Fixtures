# ext4-4k-inv-extents-006

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-006: root eh_entries of the depth-1 file /cases/EXT4-EXTENTS-004/subject set to 0 (i_block[0] = 0x0000F30A), eh_depth stays 1.
