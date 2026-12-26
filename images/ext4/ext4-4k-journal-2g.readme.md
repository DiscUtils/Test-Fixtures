# ext4-4k-journal-2g

**Facts** (generated from the build log and the tally): a 5 GiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 524288 blocks.

Volume with 4 KiB blocks and a 2 GiB internal journal (mke2fs -J size=2048): the journal inode's i_size is 0x80000000, below 4 GiB but needing large_file, which write_journal_inode sets; s_jnl_blocks[15] is 0 and [16] 0x80000000. The journal is not zeroed (lazy_journal_init), so the 5 GiB image stays sparse.
