# ext4-4k-inv-journal-013-dirty

**Facts** (generated from the build log and the tally): a 128 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

A dirty log under a version 1 journal superblock whose incompatible feature word holds the checksum v3 bit, which a version 1 superblock does not define.
