# ext4-4k-imagic

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, dir_prealloc, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, imagic_inodes, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A fresh volume edited on the unmounted image with debugfs: the obsolete compat features imagic_inodes and dir_prealloc were set (the superblock checksum is recomputed by debugfs) and the directory /cases/EXT4-INODE-021/subject has i_flags 0x82000 (extents plus IMAGIC, the AFS directory flag). Both aimed cases (the removed case "Unused AFS folder flag with its matching volume feature" (see EXT4-INODE-020) and EXT4-SB-050) are held in the tally.
