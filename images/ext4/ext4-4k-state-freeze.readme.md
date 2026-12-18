# ext4-4k-state-freeze

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

This volume was frozen with FIFREEZE while three unlinked files were still open, and then the VM lost power. The superblock is marked clean and has no needs_recovery flag, so nothing in the journal needs replaying. Even so, the orphan file still holds the three open files (orphan_present). A reader cannot trust the clean state alone: orphans may still be waiting for cleanup.
