# ext4-4k-inv-inodes-019

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-019: i_blocks of /cases/EXT4-INODE-009/subject (a 10-block file) set to 2 on the volume without huge_file, which differs from the 80 counted.
