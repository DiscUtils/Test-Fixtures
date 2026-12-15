# ext4-4k-edit-sb

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A clean volume whose primary superblock was edited on the unmounted image after the driver boot: s_overhead_clusters 0xFFFFFFFF, s_log_groups_per_flex 31, s_errors 0, s_max_mnt_count 0, s_prealloc_dir_blocks and the unused or reserved fields set, s_state with an undefined bit, s_backup_bgs set with sparse_super2 clear, and default mount option bit 12 (tune2fs -o MNTOPT_x12). The tally shows both hash-flag bits set, MNTOPT_12 and an edited state of clean. The casefold bit was made with mkfs and cleared by debugfs (so s_encoding stays set), but dumpe2fs prints the encoding only with casefold, so the tally cannot show it.
