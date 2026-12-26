# ext4-1k-dir-no-tail

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

A directory of 84 four-letter names was written without metadata_csum, so that its first block ends with 4 spare bytes, and metadata_csum was enabled afterwards with tune2fs. That block has no checksum tail while the second block has one (EXT4-CSUM-017). The volume exists for this one directory, which the checker rebuilds.
