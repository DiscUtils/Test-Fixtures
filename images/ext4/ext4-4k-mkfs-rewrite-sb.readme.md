# ext4-4k-mkfs-rewrite-sb

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; a journal.

The superblock and group descriptors were rewritten by `mke2fs -S` with has_journal on a volume made without a journal: the superblock names journal inode 8, but inode 8 was never created (debugfs shows it with mode 0 and size 0) and the state is "clean with errors". dumpe2fs stops at "Journal superblock magic number invalid!" (exit 1), debugfs opens it only in catastrophic mode, Linux refuses to mount it, and e2fsck repairs it. A reader has to fail cleanly on a journal inode that is not there.
