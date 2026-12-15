# ext4-4k-edit-bpg8

**Facts** (generated from the build log and the tally): a 200 KiB image; ext4 with 1 KiB blocks, 128-byte inodes; features dir_index, ext_attr, filetype, large_file, sparse_super; no journal.

An ext2-style volume made by mke2fs and then edited on the unmounted image: lost+found and /cases removed, s_blocks_count set to 9 and s_blocks_per_group (and clusters per group) to 8, leaving one group of blocks 1-8 with one free block. The 200 KiB image file is larger than the 9 blocks the superblock describes; the case is reader-only, a group size that mke2fs cannot make.
