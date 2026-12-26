# ext4-4k-journal-no64

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume with `64bit` and `has_journal` but no `metadata_csum`, so the journal's only feature word the driver set on its first commit was 64BIT; a host debugfs `zap_block` then zeroed the journal superblock's incompat word (offset 40, 4 bytes) after a clean unmount. The tally finds `sb.feature.64bit`, `sb.feature.has_journal` and no `jsb.feature.journal_64bit`. The volume is 8 MiB, far below 2^32 blocks, so this is the older journal form on a current volume; the journal was not written by an older kernel.
