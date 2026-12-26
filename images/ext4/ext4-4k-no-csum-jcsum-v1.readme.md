# ext4-4k-no-csum-jcsum-v1

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume made without metadata_csum, mounted with journal_checksum so the journal superblock carries the version 1 checksum feature, then given one committed, unreplayed transaction on the host with debugfs journal_open -c / journal_write / journal_close (descriptor at journal block 1, one data block, commit at block 3; needs_recovery set and the journal start at 1). A second host step zeroes the commit block's h_chksum_type, h_chksum_size and h_chksum[0] (bytes 12-13 and 16-19), a transaction committed without a checksum. EXT4-JOURNAL-014 is held in the tally; EXT4-JOURNAL-075 has no rule and is claimed from the logdump of the image.
