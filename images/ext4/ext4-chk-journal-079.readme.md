# ext4-chk-journal-079

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

the tail checksum of a one-block transaction's descriptor block is 0x5a5a5a5a, not the checksum of its content.

A wrong reader: A reader that meets a wrong value in the descriptor block tail checksum and drops the transaction without an error shows a with its old bytes (a sound reader refuses the volume or replays the copy into a).

The descriptor block ends in a checksum of its bytes, and it is wrong. Linux refuses the mount. A reader that does not check it replays the transaction, and a has the bytes of the copy.
