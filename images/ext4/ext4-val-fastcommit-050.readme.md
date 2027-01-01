# ext4-val-fastcommit-050

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A fast-commit volume left by a power cut whose fast-commit area holds a HEAD of tid 6 while the log already holds transaction 6 as a full commit, so the area is dead. Its tags create /cases/EXT4-FC-014/subject, which was removed before that full commit, so a reader that replays the stale area shows a file the volume does not have.
