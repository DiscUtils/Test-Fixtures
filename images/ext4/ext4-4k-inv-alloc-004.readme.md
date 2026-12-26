# ext4-4k-inv-alloc-004

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-004: the bit of group 0's own block bitmap block (block 2 in the parent dump, no flex_bg) cleared; group and superblock free counts raised from 948 to 949.
