# ext4-4k-inv-verity-003-size

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

A verity file whose i_size was cut to 36864 while the descriptor still says 40960. The blocks that remain verify against the tree, so only the data_size check refuses the file.
