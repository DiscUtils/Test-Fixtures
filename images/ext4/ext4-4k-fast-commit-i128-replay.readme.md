# ext4-4k-fast-commit-i128-replay

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A fast-commit volume with 128-byte inodes, left by a power cut after a warm-up full commit and one fsync of a chmod, so the dirty log is not replayed. The first fast-commit area block holds a HEAD and an INODE tag whose length field is 132 (4 + 128), the form the plan asks for. The sibling fixtures use 256-byte inodes, where the same tag is longer.
