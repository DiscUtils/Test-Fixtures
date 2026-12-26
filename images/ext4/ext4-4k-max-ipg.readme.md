# ext4-4k-max-ipg

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One 4 KiB block group holds 32768 inodes, the most one inode bitmap block can address, so every bit of the bitmap is a usable inode. Made with -N 32768; the tally confirms s_inodes_per_group is 32768 at a 4096-byte block size.
