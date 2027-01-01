# ext4-val-inode-035

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The high half of the size of a folder is 2, on a volume without the feature large_dir.

A wrong reader: A reader that uses the high half takes the folder for 8 GiB: it shows that size, or walks millions of blocks that are not there.

Linux gives the folder its low half, 4096 bytes, and lists the three files.
