# ext4-1k-fast-commit-replay

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super, sparse_super2; a journal of 4160 blocks.

A fast-commit volume with 1 KiB blocks whose subject file is 32768 blocks (32 MiB) long, left by a power cut after one fsync that followed a warm-up full commit, so the dirty log is not replayed. The first fast-commit area block holds an ADD_RANGE tag with ee_len 32768, the maximum written extent length. The file was preallocated with fallocate and then overwritten to make one extent, and sparse_super2 without backups and a journal placed near the end keep the free space contiguous.
