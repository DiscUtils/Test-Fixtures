# ext4-4k-bigalloc-noflex

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 16 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

bigalloc volume with flex_bg off and meta_bg on (with 16 KiB clusters and -g 256 the group size is 1024 blocks, eight groups), so each group's bitmaps and inode table follow its own start. The dump shows group 2, which holds no superblock backup and no journal, with BLOCK_UNINIT set. The VM steps only change the mode of /cases: a directory made in the VM would be placed in such a group and clear the flag.
