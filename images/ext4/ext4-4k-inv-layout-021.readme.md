# ext4-4k-inv-layout-021

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-LAYOUT-021: group 0's bg_itable_unused set to 60000 (above its 64 inodes per group and its 0 free inodes), checksum recomputed.
