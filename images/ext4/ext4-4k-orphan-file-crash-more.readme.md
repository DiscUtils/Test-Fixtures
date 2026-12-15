# ext4-4k-orphan-file-crash-more

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

orphan_file volume of 1024-block groups grown online while mounted (the backup superblocks copied with orphan_present set), then three open unlinked files with the middle one closed again (a zero slot between live ones), cut by EXT4_IOC_SHUTDOWN after a log flush (the orphan file block logged, not checkpointed).
