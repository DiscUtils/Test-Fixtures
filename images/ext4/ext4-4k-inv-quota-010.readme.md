# ext4-4k-inv-quota-010

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-QUOTA-010: dqdh_next_free of quota data block 5 of the user quota file (inode 3: file block 1, byte 1024 of it, in the quota-lists parent, where dqi_blocks is 8) set to 0xffffffff.
