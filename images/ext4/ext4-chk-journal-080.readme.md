# ext4-chk-journal-080

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

the data block of a one-block checksummed transaction differs from what its tag checksum was computed over.

A wrong reader: A reader that meets a wrong value in the tag checksum of the logged data block and drops the transaction without an error shows a with its old bytes (a sound reader refuses the volume or replays the copy into a).

The descriptor holds a checksum of each logged block, and that of the one block does not match. Linux refuses the mount. A reader that does not check it replays the transaction, and a has the bytes of the copy.
