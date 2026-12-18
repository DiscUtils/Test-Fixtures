# ext4-4k-inv-htree-010

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-HTREE-010: dx_countlimit.count (block offset 34, two bytes) of the dx_root becomes 0xffff, above the limit.
