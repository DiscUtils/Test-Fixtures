# ext4-4k-inv-layout-022

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LAYOUT-022: group 0's bg_itable_unused set to 63 (inodes per group minus 1) so inodes 2 to 10 lie in the uninitialised part, checksum recomputed.
