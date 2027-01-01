# ext4-val-1k-blockmap-64bit

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Block-mapped files in 1 KiB blocks (256 pointers per indirect block) on a volume that got 64bit after they were written: a dense file into the double-indirect range, written blocks on both sides of the double and triple boundaries, and a linked indirect block that is all zero.
