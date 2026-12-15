# ext4-4k-inv-xattr-024

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-024: e_value_size (block offset 40) of the first entry of the xattr block 1597 set to 16777217 (0x01000001) and, in the same fix, i_size of EA inode 17 set to the same value; the block checksum (h_checksum) recomputed after the edit with the crc32c of the block number and the block (seed from the superblock UUID), so only the named field is wrong.
