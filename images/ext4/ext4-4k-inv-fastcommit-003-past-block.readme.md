# ext4-4k-inv-fastcommit-003-past-block

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, fast_commit, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1040 blocks.

Break of EXT4-INV-FASTCOMMIT-003: two fast commits in one transaction, fc_len of the second commit's first tag (area block 1026, offset 2) set to 0x3030; its tail crc is left stale, the first commit stays valid.
