# ext4-4k-orphan-live-truncate

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; a journal of 1024 blocks.

Clean volume without orphan_file whose orphan list holds two linked files of five written blocks and size 5000: a truncate still pending; the first one's i_dtime names the second.
