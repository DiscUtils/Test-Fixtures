# ext4-4k-journal-v2-tags-32bit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One unreplayed transaction in a checksum version 2 journal without 64bit: descriptor tags of 10 bytes. A wrong tag size replays the first block only.
