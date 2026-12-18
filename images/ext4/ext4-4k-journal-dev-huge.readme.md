# ext4-4k-journal-dev-huge

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; an external journal.

Volume with 4 KiB blocks whose external journal device holds 10,485,760 blocks (a 40 GiB device made by mke2fs -O journal_dev, sparse: lazy_journal_init), above the 10,240,000-block maximum figure_journal_size sets for an internal journal: create_journal_dev takes the whole device as the journal, so the journal superblock's s_maxlen is above that bound.
