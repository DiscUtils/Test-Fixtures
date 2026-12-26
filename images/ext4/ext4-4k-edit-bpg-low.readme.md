# ext4-4k-edit-bpg-low

**Facts** (generated from the build log and the tally): a 200 KiB image; ext4 with 1 KiB blocks, 128-byte inodes; features dir_index, ext_attr, filetype, large_file, sparse_super; no journal.

An ext2-style volume of 200 blocks whose s_blocks_per_group and clusters per group were edited to 200 on the unmounted image, below the 256 that mke2fs accepts as its least. There is still one group (blocks 1-199), so nothing moved. The case is reader-only: e2fsprogs opens the volume, and the driver has no lower bound.
