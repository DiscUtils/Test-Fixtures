# ext4-4k-fast-commit-minjournal

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

A clean volume whose journal was made with `-J size=4,fast_commit_size=64`: the regular log area is the smallest jbd2 allows, 1024 blocks (the jsb's max transaction length), and 16 more blocks form the fast commit area. The superblock's total of 1040 blocks counts both areas, which is why the plan's rule (`total_journal_blocks=1024`) cannot hold beside a fast commit area. The volume was mounted once and unmounted, so the log is empty and the sequence is 7.
