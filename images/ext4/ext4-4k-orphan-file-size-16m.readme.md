# ext4-4k-orphan-file-size-16m

**Facts** (generated from the build log and the tally): a 1 GiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 8192 blocks.

orphan_file asked for at 16 MiB with -E orphan_file_size: mke2fs 1.47.4 clamps it to 8 blocks.
