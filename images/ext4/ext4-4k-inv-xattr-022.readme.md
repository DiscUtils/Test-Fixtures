# ext4-4k-inv-xattr-022

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-022: the 4-byte a_version of the system.posix_acl_access value of inode 73 (/cases/EXT4-ACL-001/subject; inode table block 45, record at byte 2048, value at record byte 228) set to 0, then the inode checksum recomputed.
