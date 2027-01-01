# ext4-val-journal-034

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume says that its log needs to be replayed, and the log holds one transaction with new bytes for the file a. The magic number of its first block is zeroed, so the log is empty: the file keeps its bytes. A reader that replays from there all the same shows the logged ones.
