# ext4-4k-inv-inline-003

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-INLINE-003: i_flags of /cases/EXT4-INODE-043/small on a 128-byte-inode volume (inline_data feature added by the parent) becomes 0x10000000 (inline data, extents cleared).
