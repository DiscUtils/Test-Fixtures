# ext4-val-journal-074

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An old copy of a is logged and then revoked by a record in the second revoke block of the next transaction, so that a reader that reads only the first revoke block replays the old copy over a. It replaces the form on ext4-val-4k-state-recovery, where no stale copy came back.
