# ext4-val-group-043

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

This disk has the largest inode count per group a 1 KiB block allows (8192, every bit of one bitmap block), and the first group is full, so its last inode is a named file. It replaces an earlier disk whose last inodes were free, where a reader that drops the last inode could not show. The files are empty.
