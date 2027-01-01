# ext4-val-group-015

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 1 KiB blocks, 16 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A bigalloc volume with 1024-byte blocks and the classic descriptor table (meta_bg is off): the first data block is 0, unlike the first block 1 of a 1 KiB volume without bigalloc. The single group holds 8192 clusters (131072 blocks per group) and there is one reserved GDT block; the volume holds no files beyond the case folder.
