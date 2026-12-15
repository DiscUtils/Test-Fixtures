# ext4-4k-inv-crypt-013

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CRYPT-013: the root inode 2 (inode table block 34, record at byte 256, i_extra_isize 32) made an encrypted directory: i_flags 0x80800, ibody magic at record byte 160, one entry (index 9, name c, 40-byte value) at 164 and a v2 context (modes 1 and 4, key id 0x11.., nonce 0x22..) at 216; inode checksum recomputed last.
