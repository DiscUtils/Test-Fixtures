# ext4-val-journal-078

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 2048 blocks.

All blocks of the journal behind its superblock are in extents with the unwritten flag, and the log is in them: one transaction with new bytes for the file a. Linux uses the blocks whatever the flag says. A reader that takes unwritten extents for zeros finds no log, and shows the old bytes.
