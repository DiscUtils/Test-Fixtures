# ext4-4k-inv-inodes-021

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-021: i_file_acl of /cases/EXT4-CSUM-005/subject set to 0x200000000 (lo 0, l_i_file_acl_high 2) on a volume without 64bit.
