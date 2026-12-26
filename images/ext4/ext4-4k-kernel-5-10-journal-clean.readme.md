# ext4-4k-kernel-5-10-journal-clean

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Default-profile volume used by the v5.10 driver only (format, then mounts by v5.10): a clean journal after commits whose superblock has no head word (jbd2 stored none before v6.5).
