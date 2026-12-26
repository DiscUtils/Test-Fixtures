# ext4-4k-inv-alloc-005

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, ext_attr, filetype, has_journal, large_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-005: the last byte (offset 4095) of the block bitmap block (block 2 in the parent dump, a 2048-block group) cleared from 0xFF to 0, a padding byte past the group's last block.
