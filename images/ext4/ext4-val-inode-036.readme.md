# ext4-val-inode-036

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The high half of the block count of a file is 1, on a volume without the feature huge_file.

A wrong reader: A reader that uses the high half says that a file of one block takes 2 TiB on the disk.

Linux gives the low half: 8 sectors.
