# ext4-4k-inv-csum-005

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-CSUM-005: the checksum field of /cases/EXT4-CSUM-012 (inode 14, 128-byte inode) set to 0xdeadbeef without recomputation (low half 0xBEEF stored).
