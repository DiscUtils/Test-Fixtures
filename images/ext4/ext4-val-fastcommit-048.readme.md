# ext4-val-fastcommit-048

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A fast-commit volume left dirty by a power cut: the log holds an INODE tag that sets the mode of a file to 0600, and the inode on disk already has the new mode (0600) with its checksum left as it was for the old one, the state of a replay that stopped halfway.
