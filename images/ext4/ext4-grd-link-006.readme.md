# ext4-grd-link-006

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

A folder has an entry "again" that names the folder above it, in which it lies: the tree of names has a loop.

A wrong reader: A reader that walks the folders goes round for ever and never ends the listing.

What fails: the entry again: Linux gives ELOOP at it. What still reads: every other object.
