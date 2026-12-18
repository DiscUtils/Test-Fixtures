# ext4-4k-inv-xattr-019

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-019: h_refcount of the shared xattr block 4242 (i_file_acl of inodes 1014 and 1015, /cases/EXT4-XATTR-011) set to 1, below its two references; block checksum recomputed. The build is repeated until inode 1014 names block 4242 (the kernel's block placement varies between builds).
