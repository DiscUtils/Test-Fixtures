# ext4-val-journal-075

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A version 1 journal checksum volume whose one unreplayed transaction over a has a commit block with zero checksum type, size and value; a reader that checks it anyway drops the transaction and shows a with its old bytes. It replaces ext4-val-journal-030, whose log wrote zeros over zeros.
