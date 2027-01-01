# ext4-val-journal-044

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

Online growth of the volume only in the log: the home superblock and group descriptors still describe the smaller volume and files already use the new groups

A wrong reader: A reader that keeps the superblock and descriptors it read before replay finds the new files' inodes and blocks beyond the volume.

The size of the volume and the descriptors of the new groups are in the log only. A reader has to read both again after the replay. Linux 7.3 does not: at the mount that replays the log it gives EIO for the four new files, at the next mount it gives all of them.
