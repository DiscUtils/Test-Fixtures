# ext4-4k-fast-commit-replay-2

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

Gap fixture for EXT4-FC-055 and EXT4-FC-063, which the crash-built `ext4-4k-fast-commit-replay` never made. The fast commit area (journal blocks 1025-1032, tid 64, every TAIL crc checked) was written by hand on the unmounted image: one commit per file of 16 blocks, each HEAD, INODE and two ADD_RANGE tags for that inode. The second tag overlaps the first as an exact, partial, containing and contained range at the file's own blocks (055) and at free blocks 2000-2063 (063, the logical range already maps other blocks). The journal sequence is 64 and its start is 1 with an empty first log block, so a replay finds the area.
