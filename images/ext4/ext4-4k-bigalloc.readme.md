# ext4-4k-bigalloc

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 64 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The base command with only `-O bigalloc -g 256` added: the default 16-block cluster, 256 clusters per group, two groups, so flex_bg metadata of both groups shares clusters. Its files test cluster accounting: a block written at logical block 3, two extents sharing one cluster, a one-byte file, a 17 KiB file, a five-extent file with a tree block, holes at the head, tail and middle of a cluster, and an external xattr block. A last debugfs edit sets the block count to 8191, one block short of a whole cluster, so the last cluster of the last group is partial.
