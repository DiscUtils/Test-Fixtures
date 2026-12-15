# ext4-4k-quota-zero-entry

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Quota feature volume whose user quota entry of id 0 was set to all-zero usage and limits (quotactl Q_SETQUOTA) while the root directory holds the dquot, checkpointed and cut by a power-off: the entry stored with dqb_itime 1.
