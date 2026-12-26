# ext4-64k-blockmap-triple

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 64 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

A block-mapped file on 64 KiB blocks with one block at file block 268451852, the first of the triple-indirect range. There the range size (16384 cubed) no longer fits in 32 bits, so a program that computes it in 32 bits sees an empty range.
