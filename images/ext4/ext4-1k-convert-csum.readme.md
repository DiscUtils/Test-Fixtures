# ext4-1k-convert-csum

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

metadata_csum switched on with tune2fs over a volume that had none: one directory whose htree root is full (count equals limit) and one whose interior node is full.
