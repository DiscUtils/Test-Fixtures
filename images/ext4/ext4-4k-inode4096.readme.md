# ext4-4k-inode4096

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 4096-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The inode record is as large as the block size (-I 4096 with -b 4096), the upper threshold of the inode size, so one image holds both the larger-than-256 case (EXT4-INODE-005) and the equal-to-block-size case (the removed case "Inode records as large as a whole block" (see EXT4-INODE-005)). The inode ratio is 16384 bytes per inode, four times the block size, because mke2fs refuses an inode table as large as the image. Both cases are held in the tally.
