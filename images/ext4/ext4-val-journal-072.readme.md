# ext4-val-journal-072

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A checksum v3 journal without 64bit holds one unreplayed transaction of 16-byte tags over files a, b and c, so that a reader that sizes the tags by 8 or 12 bytes shows b and c with their old bytes. It replaces the log of ext4-val-4k-no-64bit, which was empty.
