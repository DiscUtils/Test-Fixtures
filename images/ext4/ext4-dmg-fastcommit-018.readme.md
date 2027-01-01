# ext4-dmg-fastcommit-018

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-DMG-FASTCOMMIT-018: Crash state: fast commit blocks hold a HEAD and tags but no valid TAIL for the expected transaction id (the block with the TAIL was never written); nothing i. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Case EXT4-DMG-FASTCOMMIT-018, made by a real crash plus a host edit. After a warm-up fsync, one fsync queued a hundred new files: the single fast commit fills area blocks 1025-1033 (HEAD first, PADs between blocks, its TAIL in the last). Power was cut (poweroff); on the host the second area block (1026) was zeroed, so a scan reads the HEAD and its tags in block 1025 and then an empty block, and never reaches the TAIL. The journal start is 9 and its sequence 5, so the expected tid is 6.
