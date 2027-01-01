# ext4-chk-fastcommit-041

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Fast commit TAIL with a wrong CRC behind a good commit of the same transaction

A wrong reader: A reader that treats the bad TAIL crc as fatal for the whole log refuses the volume or drops 'first', where the TAIL check ends the replay at the last valid TAIL and keeps 'first' (linux v7.3 fs/ext4/fast_commit.c:2527-2535: JBD2_FC_REPLAY_STOP, -EFSBADCRC only when no TAIL was valid before).

The replay stops before the second commit: first is there, second is not. A reader that does not check the tail has both.
