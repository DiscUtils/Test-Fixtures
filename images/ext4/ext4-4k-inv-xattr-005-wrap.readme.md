# ext4-4k-inv-xattr-005-wrap

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-005: an attribute's e_value_size is 0xFFFFFFF0, so its sum with the value offset wraps in 32 bits to a place inside the block. The block checksum is recomputed.
