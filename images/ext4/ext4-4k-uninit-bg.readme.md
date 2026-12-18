# ext4-4k-uninit-bg

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, sparse_super, uninit_bg; a journal of 1024 blocks.

A volume whose group descriptors are protected by the uninit_bg checksum (crc16) instead of metadata_csum, with 64-byte descriptors and 256-block groups. BLOCK_UNINIT is set on groups 2, 4, 6, 13 and 14, the groups holding no metadata, and not on the last group; every group except group 0 has INODE_UNINIT. The inode tables were made lazily and the volume was mounted with noinit_itable, so no group has ITABLE_ZEROED.
