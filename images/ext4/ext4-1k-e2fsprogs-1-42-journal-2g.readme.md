# ext4-1k-e2fsprogs-1-42-journal-2g

**Facts** (generated from the build log and the tally): a 5 GiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, resize_inode, sparse_super, uninit_bg; a journal of 2097152 blocks.

Volume formatted by mke2fs 1.42.4 with 1 KiB blocks, no large_file and a 2 GiB internal journal: write_journal_inode of that release stores i_size 0x80000000 without setting large_file (it sets the feature only when i_size_high is non-zero), so the journal inode's size has bit 31 set while the superblock does not announce large_file. The journal is not zeroed (lazy_journal_init), so the 5 GiB image stays sparse.
