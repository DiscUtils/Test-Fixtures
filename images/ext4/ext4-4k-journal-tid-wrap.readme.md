# ext4-4k-journal-tid-wrap

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

The journal superblock sequence was set to 0xfffffff0 with debugfs on the host (its checksum recomputed by hand into the same command file) before 24 small write-and-`sync -f` rounds, then a log-flushing shutdown. The log starts at transaction 4294967281 (0xfffffff1) and its last commit block is sequence 8, so the ids pass 2^32 within one unreplayed log.
