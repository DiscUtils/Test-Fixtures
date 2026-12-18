# ext4-4k-inv-layout-017

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 64 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LAYOUT-017: the root directory's (inode 2) first extent start block[5] moved from 176 (parent stat) to 177, offset 1 inside its 16-block cluster.
