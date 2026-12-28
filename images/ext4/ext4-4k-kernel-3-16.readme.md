# ext4-4k-kernel-3-16

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: a metadata_csum volume with 64bit mounted with journal_checksum by the v3.16 kernel, the last release before
checksum v3: the journal superblock carries JBD2_FEATURE_INCOMPAT_CSUM_V2 and 64BIT, and the transactions it wrote use 14-byte
descriptor tags (EXT4-JOURNAL-016, the removed case "Old checksum log with 14-byte tags, 64-bit feature on" (see EXT4-JOURNAL-016)). v3.6 writes the same feature but a journal superblock checksum it then
refuses itself on the next mount ("JBD: journal checksum error"), so the v3.16 kernel builds this fixture.
