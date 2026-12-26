# ext4-4k-many-inodes

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Three directories with some 65000 subdirectories each, on a 64 MiB volume with 133040 inodes (-N 133000, -g 3072) and inline_data so that the empty subdirectories need no block. The tally shows two indexed directories with i_links_count 1 (the driver's collapse under dir_nlink; one of them had its subdirectories removed again) and one directory with i_links_count 65102 made by debugfs mkdir, without the collapse.
