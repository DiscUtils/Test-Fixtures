# ext4-4k-size-high-no-large-file

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A sparse file of 4 GiB + 5000 bytes on a volume whose large_file feature was cleared afterwards: i_size_high is in use without the feature.
