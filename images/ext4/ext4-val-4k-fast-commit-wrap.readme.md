# ext4-val-4k-fast-commit-wrap

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

fast_commit volume with a 4 MiB journal and a 64 KiB fast-commit area: a fast commit made stale by a full commit, then enough full commits that the regular log wraps past its end, cut by a power-off.
