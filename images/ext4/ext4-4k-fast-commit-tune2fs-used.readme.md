# ext4-4k-fast-commit-tune2fs-used

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1280 blocks.

fast_commit set by tune2fs, so that s_num_fc_blks is 0 and the fast commit area has the default 256 blocks; four fast commits lie in it: ten new files whose tags leave exactly 4 bytes of the first block, filled by a PAD tag of length 0; a changed inode; a grown file; a new file.
