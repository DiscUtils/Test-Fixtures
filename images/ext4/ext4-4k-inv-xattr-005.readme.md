# ext4-4k-inv-xattr-005

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-005: e_value_offs (record byte 166, 2 bytes) of the first in-inode xattr entry of inode 1003 (block 103, record at byte 2560) set to 0xFFFF, then the inode checksum recomputed.
