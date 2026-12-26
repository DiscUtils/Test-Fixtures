# ext4-4k-journal-debugfs-no-commit

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Journal without checksums holding a committed transaction followed by a transaction whose commit block is missing (written by debugfs, the commit block zeroed): the form a cut between the data writes and the commit block leaves.
