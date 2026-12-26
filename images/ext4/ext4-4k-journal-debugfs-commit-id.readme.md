# ext4-4k-journal-debugfs-commit-id

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Journal without checksums holding one transaction written by debugfs whose commit block was turned into a descriptor header of the next commit id: the scan meets another transaction where the commit belongs. Needs recovery.
