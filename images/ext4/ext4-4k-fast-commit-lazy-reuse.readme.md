# ext4-4k-fast-commit-lazy-reuse

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

A volume formatted again (lazy_journal_init, nodiscard) over one that had made a fast commit: the journal is clean and new, and its fast commit area still holds the old volume's HEAD, tags and TAIL, which create the file `old`.
