# ext4-4k-no-csum-recovery

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A volume made without metadata_csum and metadata_csum_seed, with one directory created and committed and a log-flushing shutdown left before any checkpoint. The tally finds a commit block in the log and none of the three journal checksum features in the journal superblock (only journal_64bit), so the commit block carries a commit time and no checksum.
