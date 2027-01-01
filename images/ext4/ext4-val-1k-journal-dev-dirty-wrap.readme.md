# ext4-val-1k-journal-dev-dirty-wrap

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; an external journal.

A dirty external journal with 1 KiB blocks whose log has wrapped to block 3. It catches a program that looks for the journal superblock in block 1, and one that wraps to block 1: the files s08 and later exist only behind the wrap.
