# ext4-4k-inv-extents-002

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-002: eh_depth of the depth-1 leaf block (physical block 1620, the root's ei_leaf of /cases/EXT4-EXTENTS-012/subject, read from the parent's extent listing) written 0x0101 by zap_block; no metadata_csum, so no stale checksum.
