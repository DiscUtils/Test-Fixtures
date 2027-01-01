# ext4-val-fastcommit-049

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

A fast-commit volume with a casefolded folder, left by a power cut so that the dirty log is not replayed. After CREAT Foo and LINK Bar the volume was unmounted and mounted again, so the later rm FOO looked the name up with a cold dentry cache and the UNLINK tag carries the spelling FOO for the stored name Foo.
