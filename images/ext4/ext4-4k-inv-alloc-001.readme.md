# ext4-4k-inv-alloc-001

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A one-group volume on which only group 0's stored block bitmap checksum is wrong (the right value XOR 1, descriptor checksum recomputed; the bitmap is untouched). File reads do not load the bitmap, so the difference shows to an allocator or a checker: the driver validates the bitmap when it loads it, and e2fsck reports the mismatch in pass 5.
