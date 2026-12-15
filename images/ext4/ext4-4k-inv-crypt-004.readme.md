# ext4-4k-inv-crypt-004

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CRYPT-004: flags byte (context byte 3) set to 0x0c (DIRECT_KEY and IV_INO_LBLK_64); the v2 context of inode 213 (first file of /cases/EXT4-CRYPT-013/subject; inode table block 47, record at byte 1024, context at record byte 216, from imap/inode_dump -x of the parent), then the inode checksum recomputed.
