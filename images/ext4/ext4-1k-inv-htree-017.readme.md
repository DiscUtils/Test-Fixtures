# ext4-1k-inv-htree-017

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-HTREE-017: dx_root_info.indirect_levels (block offset 30) of a two-level htree directory of 300 names becomes 0 while its entries name dx_node blocks. 1 KiB blocks keep the directory small.
