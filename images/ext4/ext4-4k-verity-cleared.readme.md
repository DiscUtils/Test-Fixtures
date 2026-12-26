# ext4-4k-verity-cleared

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A 40960-byte file was made fs-verity by the driver, then `debugfs feature ^verity` cleared the verity feature on the unmounted image. The tally holds a file inode with the verity flag on a superblock without the verity feature; its Merkle tree and descriptor were left as written.
