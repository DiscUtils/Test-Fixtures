# ext4-val-4k-fast-commit-inode-shapes

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Three fast-commit replay forms in one area: an extent tree that exists only as ADD_RANGE tags, an inode number reused by a sparse file, and tags of a name that was never created. e2fsck 1.47.4 fails on the last one.
