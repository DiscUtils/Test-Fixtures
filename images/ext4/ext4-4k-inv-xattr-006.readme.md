# ext4-4k-inv-xattr-006

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-006: e_value_offs (block offset 54) of the second entry of the shared xattr block 4242 (i_file_acl of inodes 1014 and 1015, /cases/EXT4-XATTR-011) set to 0x0FF8, so the 100-byte value ends past the block; the block checksum (h_checksum) recomputed after the edit with the crc32c of the block number and the block (seed from the superblock UUID), so only the named field is wrong.
