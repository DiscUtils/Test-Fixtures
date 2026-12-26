# ext4-4k-bigalloc-journal-part-cluster

**Facts** (generated from the build log and the tally): a 256 MiB image; ext4 with 4 KiB blocks, 2048 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1280 blocks.

A bigalloc volume with clusters of 512 blocks whose journal has 1280 blocks, two and a half clusters. The power went while the log held data and names that are not in place yet, and the log had gone past its end and on from its start.
