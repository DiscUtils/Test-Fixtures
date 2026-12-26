# ext4-4k-quota-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The quota feature is off, yet the superblock's user quota inode field holds 3 (the tally reads it as 3 while inode 3 is empty). Reserved inode 4 was edited into an initialised, empty quota file (regular, mode 0600, one link, immutable, size 0, no blocks) while the group quota inode field stays 0. The edits were made on the unmounted image with debugfs after the driver's one mount.
