# ext4-4k-inv-xattr-004

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-XATTR-004: e_name_len of the first in-inode xattr entry of inode 1003 (/cases/EXT4-XATTR-001/subject; inode table block 103, record at byte 2560, entry at record byte 164) set to 255, then the inode checksum recomputed.
