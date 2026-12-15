# ext4-4k-inv-alloc-003

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-003: block 16383 (last block, free; the parent dump lists it free) set in group 0's block bitmap with no owner; group 0 and superblock free block counts lowered from 11941 to 11940.
