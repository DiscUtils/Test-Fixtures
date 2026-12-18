# ext4-4k-no-dir-index

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume without dir_index whose build-made directory holds 400 names of 40 bytes, enough to span several blocks. The tally finds that directory with at least two blocks and no htree, so it is a plain linear multi-block directory.
