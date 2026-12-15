# ext4-4k-inv-extents-015

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-015: et_checksum of the leaf block below the root (physical block 2155, the root's ei_leaf of /cases/EXT4-CSUM-015/subject from the parent's extent listing) overwritten with 0xFFFFFFFF at block offset 4092 by zap_block.
