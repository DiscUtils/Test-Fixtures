# ext4-dmg-csum-011

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

Directory block without a checksum tail on a metadata_csum volume (no room when the feature was enabled)

A wrong reader: A reader that lists f084 alone and reports nothing, or that refuses the whole volume because of the one folder.

The folder has two blocks. The first holds ., .., f001 to f083 and no room for a checksum, the second holds f084 and has one. Linux logs "No space for directory leaf checksum", passes over the first block and lists f084 alone. e2fsck writes the folder anew with a checksum in every block.
