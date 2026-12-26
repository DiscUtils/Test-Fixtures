# ext4-4k-mmp-interval-300

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An mmp volume with the maximum update interval of 300 seconds in the superblock and check_interval 300 in the MMP block. The kernel mount had rewritten the check interval to 5, so a host debugfs step (set_mmp_value) set it back to 300 after the last mount, which also recomputed the MMP checksum.
