# ext4-4k-journal-uncommitted-visible

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A journal without checksums with one committed transaction for file a and, after it, a transaction for file b with a revoke of a's block and no commit block: the tail must neither be applied nor its revoke heeded.
