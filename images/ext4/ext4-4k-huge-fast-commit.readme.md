# ext4-4k-huge-fast-commit

**Facts** (generated from the build log and the tally): a 32 TiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, sparse_super; a journal of 266240 blocks.

64bit fast_commit volume of 32 TiB with 4 KiB blocks, sparse, left by a power cut after files in TOPDIR-spread probe directories were written and fsynced: the fast-commit area holds add-range tags whose extents start above block 2^32 (ee_start_hi non-zero) for the probes placed in the upper half, and the journal needs recovery. Its work folders are on XFS.
