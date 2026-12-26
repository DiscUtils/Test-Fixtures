# ext4-4k-convert-isize-int2

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, huge_file, large_file, sparse_super; no journal.

A volume left by `tune2fs -I 256` stopped after inode_scan_and_fix and before expand_inode_table: the run was aborted by the test_io channel at the last one-block write of the scan (block 1028, the 37th write there), which is the last write before the first table expansion. Compared with a copy of the image taken before the run, data blocks 20 to 49 hold copies of the moved blocks and inode table blocks 4 and 1028 are rewritten, while no block behind any old inode table was touched; s_inode_size is still 128 and the state is clean. The base has 1024-block groups (eight), no flex_bg, metadata_csum, resize_inode or journal.
