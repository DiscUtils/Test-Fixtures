# ext4-4k-journal-v1-32bit

**Facts** (generated from the build log and the tally): a 128 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

A volume whose journal superblock mke2fs wrote as version 1, without the 64bit and metadata_csum features, which a version 1 journal cannot carry. A reader has to accept block type 3; the driver mounts it and reads the file.
