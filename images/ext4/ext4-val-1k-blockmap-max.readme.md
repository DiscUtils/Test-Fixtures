# ext4-val-1k-blockmap-max

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A block-mapped file as long as the block tree allows with 1 KiB blocks (17247252480 bytes): its last block is the last pointer of the triple-indirect tree.
