# ext4-val-4k-huge

**Facts** (generated from the build log and the tally): a 40 TiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 262144 blocks.

64bit volume of 40 TiB with 4 KiB blocks (2^33 + 2^31 blocks, 327680 groups), sparse: more than 2^32 free and reserved blocks (-m 50), group descriptors whose bitmaps and tables lie above 2^32, the journal in the middle group (above 2^32), a backup superblock in group 78125 (5^7) whose 16-bit s_block_group_nr is capped, and objects above block 2^32: file data, an extent index leaf and xattr blocks (with their metadata_csum seeded by the 64-bit block number), each made in TOPDIR-spread probe directories, the tally naming those that landed above 2^32. Its work folders are on XFS, since ext4 holds no file of that size.
