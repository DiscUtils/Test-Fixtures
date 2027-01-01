# ext4-val-fastcommit-026

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

Case EXT4-VAL-FASTCOMMIT-026 on a hand-written area. Area block 0 holds a commit (HEAD, INODE, CREAT) whose TAIL tl is at byte 196 with fc_len 8, so it ends at byte 208; a second commit, HEAD and TAIL with nothing between, starts at byte 208 of the same block and its TAIL takes the rest of the block. Block 1 holds a third, ordinary commit; all three TAIL crcs are correct (checked with an independent crc), tid 64, journal start 1 with an empty first log block.
