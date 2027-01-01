# ext4-val-journal-073

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One unreplayed transaction logs the 600 blocks of big, so its first two descriptor blocks are full without a LAST_TAG tag; a reader that stops only at LAST_TAG shows the later blocks of big with their old bytes. It replaces ext4-val-4k-journal-debugfs, whose log changed nothing.
