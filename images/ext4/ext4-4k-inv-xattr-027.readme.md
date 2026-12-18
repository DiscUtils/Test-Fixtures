# ext4-4k-inv-xattr-027

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-027: e_name_index (block offset 33) of the first entry of the xattr block 4228 (i_file_acl of inode 1004) set to 0; block checksum recomputed. The build is repeated until inode 1004 names block 4228 (the kernel's block placement varies between builds).
