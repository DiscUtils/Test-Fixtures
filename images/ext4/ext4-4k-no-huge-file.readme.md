# ext4-4k-no-huge-file

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume has no huge_file feature, so i_blocks is a 32-bit count of 512-byte units. It holds a sparse extent file of 1.5 TiB with one 4096-byte data block at its end, an ordinary file of 40960 bytes, and a file whose inode was edited on the unmounted image to carry the EXT4_HUGE_FILE_FL flag and a non-zero i_blocks_high (set with debugfs set_inode_field blocks 0x100000008 and flags 0x000C0000), which a driver should ignore on this volume.
