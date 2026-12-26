# ext4-4k-edit-bpg8

**Facts** (generated from the build log and the tally): a 200 KiB image; ext4 with 1 KiB blocks, 128-byte inodes; features dir_index, ext_attr, filetype, large_file, sparse_super; no journal.

An ext2-style volume cut down by field edits to nine blocks of 1 KiB in one group of eight blocks: s_blocks_per_group 8, the smallest value e2fsprogs accepts.
