# ext4-4k-inv-alloc-022

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-022: /cases/EXT4-ALLOC-009/subject (inode 83, extent 1643-1647 in the parent dump) first extent start set to 1618, the first block of /cases/EXT4-ALLOC-001/subject (inode 82, extent 1618-1642).
