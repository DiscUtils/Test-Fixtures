# ext4-4k-inv-inodes-017

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INODES-017: i_size of the 2^31-byte sparse file /cases/EXT4-FILESIZE-006/subject set to 2^50 (size_lo 0, size_high 0x40000).
