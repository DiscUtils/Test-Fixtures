# ext4-val-journal-025

**Facts** (generated from the build log and the tally): a 84 GiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 10240000 blocks.

Volume with 4 KiB blocks and the largest internal journal mke2fs makes, 10,240,000 blocks (-J size=40000): the journal inode's size, 41,943,040,000 bytes, is above 2^32, so i_size_high is 9 and s_jnl_blocks[15] is 9. The journal needs half the free blocks, so the image is 84 GiB, sparse (the journal is not zeroed: lazy_journal_init).
