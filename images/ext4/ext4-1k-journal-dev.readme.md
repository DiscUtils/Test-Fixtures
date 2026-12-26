# ext4-1k-journal-dev

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

The 1 KiB-block counterpart of ext4-4k-journal-dev: the volume's journal is on a second file, `-img1`, a 2 MiB external journal device with 1 KiB blocks, so its ext4 superblock fills block 1 and the journal superblock sits in block 2. The driver mounted the volume with `journal_path=` and wrote through that journal.
