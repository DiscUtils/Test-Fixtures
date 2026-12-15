# ext4-4k-inv-alloc-009

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-009: the last byte (offset 4095) of group 0's inode bitmap block (block 25 in the parent dump; 4096 inodes use 512 bytes) cleared from 0xFF to 0, a tail padding byte.
