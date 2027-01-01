# ext4-val-4k-fc-record-details

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

fast_commit volume left dirty by a power cut: the replay applies an INODE tag to a file with an in-inode attribute, a DEL_RANGE from block 1 to the end of the file space, and an INODE tag to a file whose inode on disk already has the new mode with a stale checksum (a replay stopped halfway).
