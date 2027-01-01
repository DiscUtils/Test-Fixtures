# ext4-val-1k-tree-shapes

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Sound shapes that need a count: a full index root (extent tree and htree), an index leaf without a name, a hole between two extent leaves, linear folders of two blocks, a block of written zeros, an inode of each type. 1 KiB blocks keep the counts small.
