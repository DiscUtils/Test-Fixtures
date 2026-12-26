# ext4-4k-recovery-uuid-mismatch

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A directory and a file were written and committed with `sync -f`, then a log-flushing shutdown left the log unreplayed; no byte of the log was edited. In the first descriptor block (journal block 9) the 16 bytes after the first tag are zero, while the journal superblock s_uuid is the filesystem UUID, so the descriptor's UUID differs from the superblock's.
