# ext4-1k-kernel-6-12-casefold

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: a casefolded directory of 200 names `h❤️000` to `h❤️199` (U+2764 U+FE0F) made by the v6.12 kernel (host GCC),
whose casefold kept the Default_Ignorable U+FE0F (commit 5c26d2f1d3f5, reverted after v6.12). The dx hashes it stored are over
the name with U+FE0F, and the current fold drops it (EXT4-CASEFOLD-013): e2fsck 1.47.4 reports a bad min and max hash for every
leaf block. Observed reader behaviour: the v7.3 view lists only 122 of the 200 names, since its hash-ordered readdir of the
htree skips entries whose recomputed hash falls outside their leaf's range; the names are still there in the dump.
