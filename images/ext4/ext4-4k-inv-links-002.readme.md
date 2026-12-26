# ext4-4k-inv-links-002

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 2048 blocks.

Break of EXT4-INV-LINKS-002: i_block[0] of the block-mapped slow symlink /cases/EXT4-SYMLINK-005/subject becomes 0, unmapping its only block.
