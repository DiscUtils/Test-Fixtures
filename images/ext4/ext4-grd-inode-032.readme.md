# ext4-grd-inode-032

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The size of a sparse file without a block is 2^50 bytes, more than an extent map can address at a block size of 4 KiB.

A wrong reader: A reader that trusts the size allocates, or gives out, a petabyte of zeros.

What fails: the file: Linux gives EUCLEAN at its name. What still reads: every other object.
