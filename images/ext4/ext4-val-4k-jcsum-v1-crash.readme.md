# ext4-val-4k-jcsum-v1-crash

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A journal to replay whose commit blocks hold the version 1 checksum: crc32 over the transaction (mount option journal_checksum, no metadata_csum).
