# ext4-4k-inv-xattr-003

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-003: h_checksum (block offset 16, 4 bytes) of the xattr block 4228 (i_file_acl of inode 1004, /cases/EXT4-XATTR-003/subject) overwritten with 0x55555555, left wrong on purpose. The block number is the parent's; the build is repeated until inode 1004 names block 4228 (the kernel's block placement varies between builds).
