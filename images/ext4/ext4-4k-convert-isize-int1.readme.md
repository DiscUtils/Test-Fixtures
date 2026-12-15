# ext4-4k-convert-isize-int1

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, huge_file, large_file, sparse_super; no journal.

A volume left by `tune2fs -I 256` stopped part-way through expand_inode_table: the run was aborted by the test_io channel right after it wrote the new, longer inode table of group 2 (groups 0 to 2 laid out with 256-byte inodes). Groups 3 and 4 still hold their 128-byte tables with file data right behind them, and the superblock still says 128-byte inodes because tune2fs writes it only at close. The groups are 1024 blocks each (eight in all), with no flex_bg, metadata_csum, resize_inode or journal so that the table sizes alone decide the layout. It covers the interrupted-inode-resize stage of EXT4-CONVERT-015 and EXT4-STATE-017.
