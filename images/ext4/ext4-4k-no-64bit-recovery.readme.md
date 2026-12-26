# ext4-4k-no-64bit-recovery

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A volume made without 64bit: a directory is created and committed, then removed and committed, and a log-flushing shutdown leaves both transactions unreplayed. The tally finds a revoke block in the log and no journal_64bit feature in the journal superblock (journal_incompat_revoke and journal checksum v3 are set), so the revoke records are 4 bytes.
