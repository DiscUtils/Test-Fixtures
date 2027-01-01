# ext4-val-group-044

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Group 24 is marked "no inode in use" (INODE_UNINIT), and 16 names point to inodes in it.

A wrong reader: A reader that takes the inodes of such a group for empty drops the files, or fails them.

Linux looks at the flag only when it gives out inodes: every file is there in full.
