# ext4-4k-fast-commit-no-csum-replay

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A fast-commit volume without metadata_csum, left by a power cut after a warm-up full commit and one fsync of a chmod, so the dirty log is not replayed. The first fast-commit area block holds a HEAD and an INODE tag (length field 164, 4 + 160) written without any checksum maintenance on the file system.
