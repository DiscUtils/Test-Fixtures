# ext4-val-group-024

**Facts** (generated from the build log and the tally): a 17179869180 KiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 262144 blocks.

Volume without 64bit at the largest block count it can have, 2^32-1 blocks of 4 KiB (16 TiB less one block, 131072 groups): s_blocks_count_lo is 4294967295 and the high word is neither written nor read. The image is sparse (lazy inode tables and journal); its work folders are on XFS, since ext4 holds no file of that size.
