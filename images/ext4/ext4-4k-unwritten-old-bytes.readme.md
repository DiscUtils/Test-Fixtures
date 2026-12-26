# ext4-4k-unwritten-old-bytes

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Unwritten extents over blocks that hold other bytes (0x5a): a file that is one unwritten extent within its size, and a file with one written block in the middle of an unwritten extent.
