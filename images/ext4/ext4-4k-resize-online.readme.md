# ext4-4k-resize-online

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume the driver grew while mounted (EXT4_IOC_RESIZE_FS) from 16 MiB to 48 MiB, 4 groups to 12 with `-g 1024`. The kernel copied its live superblock into every backup, including the new group 9: the backups at blocks 1024, 3072, 5120, 7168 and 9216 all have needs_recovery and orphan_present set and the new block count 12288, while the primary, rewritten at unmount, has neither flag. A reader that trusts a backup sees the state as of the resize, not of the unmount.
