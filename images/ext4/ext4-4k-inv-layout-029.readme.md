# ext4-4k-inv-layout-029

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LAYOUT-029: resize_inode cleared and s_reserved_gdt_blocks set to 0 while inode 7 keeps its double-indirect block.
