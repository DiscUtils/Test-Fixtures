# ext4-val-journal-001

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The journal's inode has no extents flag: its blocks are found through a block map, as on a volume that began as ext3. The log holds one transaction that was never replayed, with new bytes for the file a. A reader that maps the journal by extents finds no log, and shows the old bytes.
