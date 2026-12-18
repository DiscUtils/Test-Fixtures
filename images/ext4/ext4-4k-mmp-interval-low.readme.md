# ext4-4k-mmp-interval-low

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An mmp volume whose superblock update interval is 3 seconds, below the 5-second minimum check interval. The MMP block, as left after one kernel mount and unmount, holds check_interval 5, larger than the update interval, so a reader must take the check interval from the MMP block and not from the superblock.
