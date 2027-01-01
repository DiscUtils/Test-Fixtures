# ext4-val-fastcommit-051

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A fast-commit volume left by a power cut: /cases/EXT4-FC-022/subject was written (four blocks) and mapped in a full commit, then blocks 1-2 were punched and the fsync wrote a fast commit with DEL_RANGE (lblk 1, len 2). A replay that ignores DEL_RANGE leaves the old blocks mapped.
