# ext4-4k-swap-boot

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Inode 5, the reserved boot loader inode, holds data here. EXT4_IOC_SWAP_BOOT on a 20000-byte file moved that file's extent tree (one extent of 5 blocks), size and block count to inode 5, and left the file itself empty. A reader that treats inode 5 as always empty, or that lists only inodes reachable from the root, should still account for these blocks.
