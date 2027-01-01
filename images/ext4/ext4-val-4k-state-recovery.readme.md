# ext4-val-4k-state-recovery

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A journaled volume cut with EXT4_IOC_SHUTDOWN (log flushed, no unmount): needs_recovery is set, s_state is still valid, and the log from block 611 (transaction 10) holds five committed transactions not yet checkpointed. They include a transaction with two revoke blocks (520 directories removed) and 8-byte records with a crc32c tail (journal_64bit, checksum v3), a mkdir whose block a later transaction revokes, and the creation of 4300 files, whose first transaction (13) needs two descriptor blocks. The image is the state as left; recovery is the reader's to apply.
