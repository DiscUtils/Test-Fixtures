# ext4-grd-symlink-018

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

The size of a short symbolic link is 0, though its target of 18 bytes is in the inode.

A wrong reader: A reader that takes the length of the target from i_size gives an empty target without an error, or takes 1 from 0.

What fails: the link: Linux gives EUCLEAN at its name. What still reads: every other object.
