# ext4-val-4k-no-64bit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A metadata_csum volume formatted without 64bit, so its group descriptors are 32 bytes and its bitmap checksums are 16-bit. The journal superblock carries journal_checksum_v3 without journal_64bit, from the transactions the driver committed (journal sequence 7), which gives 16-byte descriptor tags.
