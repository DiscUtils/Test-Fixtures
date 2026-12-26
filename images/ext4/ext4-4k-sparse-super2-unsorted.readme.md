# ext4-4k-sparse-super2-unsorted

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super, sparse_super2; a journal of 1024 blocks.

Volume of 16 groups of 256 blocks with sparse_super2 whose two s_backup_bgs entries (1 and 15, where the backups are) are swapped to 15 then 1.
