# ext4-val-1k-stale-inode-table

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A volume formatted again over an older one (lazy_itable_init, nodiscard): old inode records stay in the parts of the inode tables that the new volume says are unused.
