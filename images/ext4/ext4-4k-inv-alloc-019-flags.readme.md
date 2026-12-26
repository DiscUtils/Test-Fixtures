# ext4-4k-inv-alloc-019-flags

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, huge_file, large_file, resize_inode, sparse_super; no journal.

Group 1 holds files but is flagged as never used, on a volume without group checksums, where the flags must be ignored.
