# ext4-val-dir-025

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Two entries of one folder have the same name, aa, and point to two files.

A wrong reader: A reader that puts the names in a table fails on the second one, or loses it, or the name behind it.

Linux lists both, and opens the first of them by that name: two lines with one name and the content of the first file.
