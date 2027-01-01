# ext4-val-htree-007

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_dir, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

One directory holds 48,000 hard links of 255-byte names to a single empty file, added through the driver on a large_dir volume. The tally finds that directory with an htree of at least three levels (root indirect_levels 2), which the driver only builds when large_dir is set.
