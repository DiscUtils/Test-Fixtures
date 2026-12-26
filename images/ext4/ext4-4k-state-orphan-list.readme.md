# ext4-4k-state-orphan-list

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, sparse_super; a journal of 1024 blocks.

A volume without orphan_file left by a power cut with four open unlinked files held (three of 9000 bytes and one empty), after an EXT4_IOC_CHECKPOINT so the chain is on disk: s_last_orphan is 18 and the tally counts 4 orphans, with needs_recovery still set. The superblock state carries the ORPHAN_FS bit (0x0005, set by a host edit before the mount, kept through the crash). The image is read as left, with no journal replay.
