# ext4-4k-journal-v1-csum

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; a journal of 1024 blocks.

A metadata_csum volume without 64bit that tune2fs gave a version 1 journal after its only mount. The driver cannot set the journal checksum feature on a version 1 superblock and refuses the mount.
