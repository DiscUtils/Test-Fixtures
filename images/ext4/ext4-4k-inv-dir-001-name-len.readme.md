# ext4-4k-inv-dir-001-name-len

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-001: in a linear folder holding a and b (no metadata_csum) the name_len of entry a goes from 1 to 12 while its rec_len stays 12.
