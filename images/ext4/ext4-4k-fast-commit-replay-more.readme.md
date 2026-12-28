# ext4-4k-fast-commit-replay-more

**Facts** (generated from the build log and the tally): a 256 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 4160 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-FC-027: INODE tag whose raw inode has i_links_count 0. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

fast_commit volume cut by a power-off with unreplayed fast commits: a 128 MiB unwritten range (split ADD_RANGE tags), an INODE tag of an unlinked open file (link count 0), a CREAT tag of a name that is not valid UTF-8. The 128 MiB range and the raw name serve no case here; the removed case "Long block range split over several fast commit records" (see EXT4-FC-066) and EXT4-FC-047 are on ext4-4k-fast-commit-ranges.
