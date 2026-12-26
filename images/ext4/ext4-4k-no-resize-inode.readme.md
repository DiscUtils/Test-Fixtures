# ext4-4k-no-resize-inode

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A volume made with resize_inode off (otherwise the ext4 defaults) at 8 MiB, so there is no inode 7 resize map and no reserved GDT blocks. Made with mkfs -O ^resize_inode; the above-2^32-blocks route is not used.
