# ext4-4k-kernel-4-19-i128

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: 128-byte inodes written by the v4.19 kernel, which stores a time as its low 32 bits without clamping (up to v5.3):
`touch -d @2147483648` leaves i_atime and i_mtime 0x80000000, read back as 1901-12-13 (EXT4-TIME-017). Current kernels clamp
such a time to 0x7FFFFFFF.
