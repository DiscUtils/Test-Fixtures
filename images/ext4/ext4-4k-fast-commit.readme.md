# ext4-4k-fast-commit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1040 blocks.

A clean volume formatted by mke2fs with `-O fast_commit` and no journal options, so the journal carries the default fast commit area. The tally shows a fast commit length of 16 blocks (1040 minus 1024), a journal start of 0 and no journal fast-commit incompat bit, since nothing has been mounted with a fast commit yet. It is the base for the fast commit flag and area-size cases; no fast commit has been written to the area.
