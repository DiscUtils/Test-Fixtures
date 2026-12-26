# ext4-4k-journal-wrap-revoke

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A journal without checksums whose four transactions run from sequence 0xfffffffe to 1: a revoke after the wrap cancels a copy before it, and a revoke before the wrap does not cancel a copy after it.
