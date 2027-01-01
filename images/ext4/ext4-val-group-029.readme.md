# ext4-val-group-029

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The unused tail of an inode table (bg_itable_unused of group 0) reaches over an inode that is in use: the count says 2039 where 2031 are unused.

A wrong reader: A reader that takes every inode behind the mark for empty hides the file whose name points to one of them.

Linux reads bg_itable_unused only when it initialises or allocates inodes, never to look one up: every file is there.
