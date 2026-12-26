# ext4-4k-resize-int-edit

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

The image file is 24 MiB: it was made with 256-block groups at 16 MiB and grown offline by `resize2fs -f` to 24M, which switched on meta_bg. The primary superblock was then set back to the old counts (4096 blocks, 1024 inodes) with the ERROR_FS state bit set, in one debugfs session so the descriptor table written with it still covers the grown size; the tally reads block count 4096, inode count 1024 and state errors. The backup superblocks were not touched by the edit.
