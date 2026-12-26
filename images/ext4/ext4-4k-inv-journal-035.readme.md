# ext4-4k-inv-journal-035

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

Break of EXT4-INV-JOURNAL-035: inode 8 of the external-journal filesystem given i_links_count 1 while s_journal_inum is 0.
