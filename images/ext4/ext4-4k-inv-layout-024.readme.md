# ext4-4k-inv-layout-024

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, sparse_super, uninit_bg; a journal of 1024 blocks.

Break of EXT4-INV-LAYOUT-024: group 8 (flags 0x1, 0 free blocks so it holds data per the parent dump) bg_flags ORed with BLOCK_UNINIT to 0x3, checksum recomputed.
