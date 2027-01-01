# ext4-val-journal-071

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A 64bit volume whose journal lacks the 64bit feature holds one unreplayed transaction of 8-byte tags over files a, b and c, so that a reader that sizes the tags by the volume's 64bit feature shows b and c with their old bytes. It replaces ext4-val-journal-007, whose log was empty.
