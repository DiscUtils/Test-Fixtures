# ext4-4k-orphan-file-csum-later

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

orphan_file volume made without metadata_csum, then checked and given metadata_csum by tune2fs: the orphan block tails keep ob_checksum 0.
