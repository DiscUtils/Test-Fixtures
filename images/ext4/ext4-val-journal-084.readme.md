# ext4-val-journal-084

**Facts** (generated from the build log and the tally): a 128 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

The superblock of the journal is version 1 and has a bit set where version 2 keeps its incompatible features (0x10, checksums of version 3); the log has a transaction to replay.

A wrong reader: A reader that takes the bit for a feature steps through the log by the tags of version 3 and refuses it or replays it wrongly.

Linux gives a version 1 superblock no features and replays the log by the plain tags: the three files have the logged bytes.
