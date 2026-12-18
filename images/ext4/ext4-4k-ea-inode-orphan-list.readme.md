# ext4-4k-ea-inode-orphan-list

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, sparse_super; a journal of 1024 blocks.

The orphan list begins at s_last_orphan 16 and holds two held-open unlinked files (the tally counts 2 orphans), with no orphan_file. One has an external attribute block (user.big, 3000 bytes) and the other a 16 KiB attribute whose value lives in an EA inode that is still linked. The volume was cut with the journal still to replay.
