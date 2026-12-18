# ext4-4k-mmp-block0

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume with multi-mount protection whose superblock has s_mmp_block 0 while the mmp feature bit is still set. The block number was first set past the end of the volume with debugfs on the unmounted image, then e2fsck -f -y repaired it to 0. The dump shows MMP block number 0 and an update interval of 5 (unchanged).
