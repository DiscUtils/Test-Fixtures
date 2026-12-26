# ext4-4k-inv-journal-024

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; no journal.

Break of EXT4-INV-JOURNAL-024: the has_journal feature cleared while s_journal_inum stays 8 and inode 8 stays in use.
