# ext4-4k-hash-seed-zero

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The 16 bytes of s_hash_seed were zeroed with debugfs on the freshly formatted image, then the driver added 400 names of 40 bytes to one directory; the tally finds that directory as an htree. The primary superblock bytes at offset 0xEC read all zero, and dumpe2fs prints no Directory Hash Seed line for it, so the tally has no directory_hash_seed fact for this image.
