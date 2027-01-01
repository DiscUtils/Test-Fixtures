# ext4-val-super-003

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An MMP volume left by `e2fsck -f -y` aborted by the test_io channel at the second write of the MMP block (1099), which is the write of the fsck sequence made by ext2fs_mmp_start; e2fsck never reached its closing write that would mark MMP clean. The MMP block shows sequence 0xe24d4d50 and node name `corpus-host` (the run had a private hostname so no build machine name is stored), with the MMP update interval 1 so the start-up wait was short. The superblock state reads "clean". The mmp_device_name field holds a truncated build path of the working copy that the checker recorded.
