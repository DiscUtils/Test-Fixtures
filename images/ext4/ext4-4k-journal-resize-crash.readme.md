# ext4-4k-journal-resize-crash

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

An online resize that is only in the log: the home superblock and descriptors describe half the volume and the new files use inodes in the new groups. A reader must read superblock and descriptors again after replay; the v7.3 driver does not on the recovering mount and fails those files with EIO.
