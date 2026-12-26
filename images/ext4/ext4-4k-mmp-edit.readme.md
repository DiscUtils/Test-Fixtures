# ext4-4k-mmp-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Its MMP block was moved to the last block (2047) and edited on the unmounted image with debugfs. The tally shows a 64-byte node name of 0x41 bytes with no NUL, sequence e24d4d4f, check interval 1 and s_mmp_update_interval 0, with a valid MMP checksum (e2fsck -fn passed in a scratch run). The pad bytes at 114 and the tail of the block after byte 1024 were set non-zero by zap_block; those and the block position are not in the tally.
