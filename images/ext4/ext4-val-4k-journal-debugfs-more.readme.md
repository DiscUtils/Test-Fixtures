# ext4-val-4k-journal-debugfs-more

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A log without checksums that debugfs wrote, with bytes edited by hand; it needs recovery. Files a to e have old bytes in their blocks and new ones in the log. The second tag of c, d and e carries a UUID of its own, which few writers give after the first tag. One revoke block ends inside an entry whose four bytes, read as a whole one, name the block of a. Another has an r_count below its header and an entry that names the block of b. A right reader shows the new bytes in all five; each mistake leaves e, a or b with the old ones.
