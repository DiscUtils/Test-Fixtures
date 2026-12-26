# ext4-4k-inv-dir-001

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-DIR-001: in a new directory on a volume without metadata_csum holding a and b, the rec_len of entry a (block offset 28) goes from 12 to 8 (below the 12-byte minimum).
