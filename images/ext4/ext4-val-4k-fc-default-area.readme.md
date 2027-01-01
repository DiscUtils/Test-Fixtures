# ext4-val-4k-fc-default-area

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1280 blocks.

A fast commit area of the default 256 blocks (s_num_fc_blks 0, fast_commit set later by tune2fs) holding two fsynced files. It catches a program that takes such an area as empty or misplaced, and one that replays an unwritten range tag as written: the 64 KiB preallocated file must read as zeros although its blocks hold 0x5a.
