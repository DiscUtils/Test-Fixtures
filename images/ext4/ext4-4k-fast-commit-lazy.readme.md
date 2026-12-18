# ext4-4k-fast-commit-lazy

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

The journal was made with `-E lazy_journal_init=1` on a fresh image file, so its 16-block fast commit area was never written by mke2fs and, as the log is clean (journal start 0, tally), nothing has fast-committed into it. It was mounted and unmounted by the driver without a fast commit. A reader sees fast_commit set and an area length above zero with no head tag to find; because the image file was new, the unwritten area reads as zeros, not as stale data of an earlier file system.
