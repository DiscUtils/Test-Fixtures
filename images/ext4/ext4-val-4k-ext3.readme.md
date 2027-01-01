# ext4-val-4k-ext3

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, ext_attr, filetype, has_journal, large_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume made with mke2fs -t ext3 at 4 KiB blocks: block-mapped files, no group descriptor checksums and a journal whose superblock carries no feature bits (8-byte tags), written to by one mount. One sparse file has its only data block at file offset 2194719879168, block 535820283, the top of the range the 32-bit i_blocks limit leaves (computed, not probed past it), so its map goes through the triple indirect block; its size is 2194719883264 bytes.
