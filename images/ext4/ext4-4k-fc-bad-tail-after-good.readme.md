# ext4-4k-fc-bad-tail-after-good

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Two fast commits of one transaction, the second with a wrong CRC in its TAIL. The replay keeps the first commit and stops: 'first' exists, 'second' does not, and the volume is not refused.
