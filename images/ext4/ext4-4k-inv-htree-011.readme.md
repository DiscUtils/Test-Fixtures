# ext4-4k-inv-htree-011

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-HTREE-011: dt_checksum (block offsets 4092-4095) of the dx_root of an htree directory on a metadata_csum volume becomes 0xa5a5a5a5.
