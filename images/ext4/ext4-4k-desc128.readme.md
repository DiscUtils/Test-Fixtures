# ext4-4k-desc128

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The superblock's group descriptor size is 128, so each descriptor is twice the 64-byte size that 64bit alone needs; the extra 64 bytes are padding that the descriptor checksum still covers. The volume has two groups and no files beyond the case folder.
