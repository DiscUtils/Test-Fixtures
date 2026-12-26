# ext4-4k-fast-commit-crash-badsecond

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Case EXT4-FC-039, made by a real crash plus a host edit. The VM fsynced a warm-up file, then one file (the first fast commit, journal block 1025: HEAD, INODE, CREAT, INODE, TAIL, tid 6, crc checked), then forty new files in the same transaction and one more fsync (a second commit with no HEAD). Power was cut (poweroff); on the host the area blocks 1027-1039 were zeroed, so the second commit keeps only its first block (1026, ending in a PAD) and has no TAIL. The journal start is 9 and its sequence 5, so the expected tid is 6.
