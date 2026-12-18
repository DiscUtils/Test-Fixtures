# ext4-4k-sparse-super2-unsorted

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super, sparse_super2; a journal of 1024 blocks.

A sparse_super2 volume of 256-block groups whose s_backup_bgs was swapped by a host debugfs step from the mke2fs order 1, 7 to 7, 1. Both entries still name groups that hold backups (the dump shows them at blocks 256 and 1792); the group descriptors and bitmaps were left as mke2fs wrote them. It covers unsorted backup group entries.
