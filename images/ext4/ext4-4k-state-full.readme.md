# ext4-4k-state-full

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume with every block in use: the superblock and the only group both report 0 free blocks, after two files written through the driver (the second sized to the last free blocks). It has no extents and no 64bit, so the driver keeps no reserved clusters back and the files are block-mapped. It exists for readers' full-volume allocation state.
