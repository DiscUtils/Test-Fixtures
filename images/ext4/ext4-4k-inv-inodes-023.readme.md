# ext4-4k-inv-inodes-023

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal.

Break of EXT4-INV-INODES-023: the first inode table block of group 0 (physical block 34, inodes 1 to 32 at 128 bytes, from the parent's dumpe2fs) filled with 0x55 by zap_block; the inode checksums are left stale.
