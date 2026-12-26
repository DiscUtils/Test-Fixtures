# ext4-1k-htree-hash-run-nodes

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Two names of equal hash lie on both sides of an index node boundary of a two-level directory index. A reader that does not go up to the root for the continuation lists the second name but cannot open it.
