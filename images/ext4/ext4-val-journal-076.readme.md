# ext4-val-journal-076

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A checksum v3 transaction over a whose commit block is torn after byte 512; a reader without the partial commit checksum test drops or refuses it and shows a with its old bytes. It replaces ext4-val-journal-031, whose log wrote zeros over zeros.
