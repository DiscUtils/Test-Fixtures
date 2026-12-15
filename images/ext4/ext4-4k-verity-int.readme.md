# ext4-4k-verity-int

**Facts** (generated from the build log and the tally): a 56 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, resize_inode, sparse_super, verity; a journal of 1024 blocks.

A volume with the verity feature that lost its VM (EXT4_IOC_SHUTDOWN with log flush) while FS_IOC_ENABLE_VERITY was running on a 32 MiB file, once eight blocks of Merkle tree had been reserved past the data; the journal is committed and not replayed. The file is inode 14 with the verity flag not set; a host debugfs step then removed its directory entry and set its link count to 0, which is what the "inode on the orphan list" rule reads (the tool opens the file by name, so the entry could not be removed before the crash). The orphan chain itself exists only after the journal is replayed.
