# ext4-chk-journal-081

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

the checksum in the commit block of a one-block checksummed transaction is 0x5a5a5a5a, not the checksum of the transaction.

A wrong reader: A reader that meets a wrong value in the checksum v3 commit block checksum (crc32c of the commit block) and drops the transaction without an error shows a with its old bytes (a sound reader refuses the volume or replays the copy into a).

The commit block holds a checksum of itself, and it is wrong. Linux refuses the mount. A reader that does not check it replays the transaction, and a has the bytes of the copy.
