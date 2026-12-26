# ext4-4k-inv-state-011

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, needs_recovery, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-STATE-011: i_dtime of the last orphan chain member, inode 14 (chain 18, 16, 15, 14, read from the parent), set to 18, the s_last_orphan head, closing the chain into a cycle.
