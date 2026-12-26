# ext4-4k-hurd-no-filetype

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, flex_bg, large_file, resize_inode, sparse_super; no journal.

A Hurd volume as mke2fs -o hurd makes it: without the filetype feature, so that folder entries state no type.
