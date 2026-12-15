# ext4-4k-inv-mmp-001

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-MMP-001: s_mmp_block set to 4294967295, at or above the block count (debugfs -c so the open starts no MMP).
