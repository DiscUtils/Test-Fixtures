# ext4-val-1k-journal-revoke-visible

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An ext3-form journal (8-byte tags, 4-byte revoke records, no checksums) written by debugfs: file a is logged with old bytes and revoked one transaction later, file b is revoked and logged again one transaction later, and the first descriptor tags a, c, d, e and f, so a revoked tag is followed by four that must be replayed.
