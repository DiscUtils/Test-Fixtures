# ext4-4k-inv-alloc-001

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-001: group 0's bg_block_bitmap_csum (0x9775e28e in the parent dump, low half xor 1) set to 0x9775e28f, descriptor checksum recomputed.
