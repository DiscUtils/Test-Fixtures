# ext4-4k-journal-debugfs

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Journal layouts that only debugfs's journal writer produces, left unreplayed: the tally counts 8 commits, 7 descriptor blocks and 5 revoke blocks. The log was written on the unmounted image with `journal_open`, `journal_write` and `journal_close`, and the filesystem is created without 64bit so tags are 8 bytes and revoke records 4 bytes. It includes a 600-block transaction whose first descriptor is full without a last-tag tag, a revoke-only transaction, data plus revoke blocks in one transaction, a two-block revoke list, and a block repeated in two tags and in two revoke records.
