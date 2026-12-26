# ext4-4k-inv-inline-004

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INLINE-004: e_value_inum of the system.data entry (inode 36, inode table block 34 + 2, block offset 768 + 168 = 936) of the 61-byte inline file becomes 20, then the inode checksum is recomputed. Numbers from the parent's view (object 36) and dump (inode table at block 34, 256-byte inodes).
