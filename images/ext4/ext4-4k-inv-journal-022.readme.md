# ext4-4k-inv-journal-022

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

Break of EXT4-INV-JOURNAL-022: the filesystem's s_journal_uuid set to 11111111-2222-3333-4444-555555555555, not the journal device's UUID.
