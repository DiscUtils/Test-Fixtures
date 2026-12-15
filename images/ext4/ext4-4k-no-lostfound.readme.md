# ext4-4k-no-lostfound

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A default-format volume on which the empty lost+found was removed with rmdir through the driver. The root directory view lists no lost+found entry (the same view lists it on the sibling fixture ext4-4k-no-dir-index), so the root block has the entry's space merged or left as slack.
