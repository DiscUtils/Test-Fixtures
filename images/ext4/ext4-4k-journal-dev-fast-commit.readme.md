# ext4-4k-journal-dev-fast-commit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; an external journal.

A fast_commit volume whose journal is the 16 MiB external journal device `-img1`. The driver set the fast-commit incompat bit (dumpe2fs prints FEATURE_I5) in the device's journal superblock while mounted and, after an fsync, the VM lost power: the volume needs recovery and the device's journal starts at block 10. dumpe2fs prints a fast commit length of 0 for the device.
