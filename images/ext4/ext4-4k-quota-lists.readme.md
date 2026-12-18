# ext4-4k-quota-lists

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Quota feature volume (hidden quota inodes, version 1 files) with usage for 29 user and group ids, then every file of three ids removed (two data blocks on the free-entry list, an emptied data block on the free-block list), and limits set by setquota: ordinary limits, and block and inode hard limits above 32 bits.
