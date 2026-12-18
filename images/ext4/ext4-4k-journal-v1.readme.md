# ext4-4k-journal-v1

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume was formatted and mounted once in the normal way, then its journal superblock (inode 8, block 0) was rewritten on the unmounted image to version 1: the block type is 3, and the feature words, checksum type and checksum are zero. A version 1 journal superblock cannot take the 64bit or checksum features that the volume has, so a driver that loads the journal has to refuse it or fall back; the image holds the state for readers that parse the journal superblock and for the mount refusal cases. The journal is clean (start 0, sequence 7), so no replay is involved.
