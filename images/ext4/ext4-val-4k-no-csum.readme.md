# ext4-val-4k-no-csum

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume formatted without metadata_csum, metadata_csum_seed and uninit_bg, so no structure carries a checksum. The tally shows neither feature on the superblock, a journal with only the 64bit feature, and an orphan file. It also holds an empty directory of one block, a file with a depth-1 extent tree, and a file whose xattr is in an external block. Block group flags are not shown by dumpe2fs without group checksums, so the tally lists none.
