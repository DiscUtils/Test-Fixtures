# ext4-val-4k-journal-revoke-counts

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A journal without checksums: one block logged, revoked, logged again and revoked again, a block logged and revoked in one transaction, and after them a transaction without commit block whose commit place holds an old commit block.
