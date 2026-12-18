# ext4-4k-quota-blockmap

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Formatted with quota and without extent (and without 64bit, which mkfs requires then), so the immutable quota inodes 3 and 4 are mapped by block pointers instead of an extent tree; the tally's rule for case EXT4-QUOTA-008 holds on both. It tests a reader that opens the quota files through the classic block map.
