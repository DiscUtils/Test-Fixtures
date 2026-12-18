# ext4-4k-many-inodes-no-dir-nlink

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One directory holds 65,000 subdirectories made through the driver, which stored its link count as 1; tune2fs then cleared dir_nlink on the host (the feature list above no longer has it). The tally finds that directory as an htree with 65,000 entries and i_links_count 1. The volume needs inline_data (not in the plan row) so the subdirectories take no blocks.
