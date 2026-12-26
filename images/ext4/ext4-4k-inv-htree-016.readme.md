# ext4-4k-inv-htree-016

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-HTREE-016: the first dx_entry block of the dx_node at logical block 509 (the u32 at offset 36 of the dx_root of the 7500-name two-level directory, read from the HTREE-007 build) becomes 509, the node itself.
