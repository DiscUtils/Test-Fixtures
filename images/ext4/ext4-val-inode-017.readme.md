# ext4-val-inode-017

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

This fixture holds a regular file whose i_blocks uses the high word l_i_blocks_high: 2^32 + 8 sectors on a huge_file volume,
with the HUGE_FILE inode flag clear, so the 48-bit count is in 512-byte units. The file really has one 4 KiB block; the count
is a debugfs set_inode_field edit (inode checksum recomputed) because a file allocating more than 2 TiB is past the image size
rule. It is the small route of EXT4-VAL-INODE-017, whose plan home ext4-val-4k-huge needs a volume of tens of TiB.
