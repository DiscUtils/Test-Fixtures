# ext4-4k-inv-htree-014

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-HTREE-014: s_hash_seed becomes sixteen 0xa5 bytes, so the names of an htree directory of 300 entries no longer hash into the ranges stored in the index.
