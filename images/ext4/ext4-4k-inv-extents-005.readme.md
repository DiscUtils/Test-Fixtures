# ext4-4k-inv-extents-005

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-005: root eh_entries of the empty extent file /cases/EXT4-EXTENTS-001/subject set to 5 above eh_max 4 (i_block[0] = 0x0005F30A).
