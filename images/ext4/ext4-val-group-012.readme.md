# ext4-val-group-012

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The superblock's group descriptor size is 1024, the largest accepted value, on 1024-byte blocks, so one descriptor fills a whole block. The volume has a first data block of 1 and 256 reserved GDT blocks, and holds no files beyond the case folder.
