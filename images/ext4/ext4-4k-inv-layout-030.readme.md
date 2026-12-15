# ext4-4k-inv-layout-030

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LAYOUT-030: the bad block inode (inode 1) i_block[0] set to 2, group 0's block bitmap block (parent dump).
