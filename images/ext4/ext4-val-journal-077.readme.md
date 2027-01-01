# ext4-val-journal-077

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One unreplayed transaction over a whose first-tag UUID differs from the journal superblock; a reader that compares the two and skips the transaction shows a with its old bytes. It replaces ext4-val-journal-037, whose home blocks already held the log's result.
