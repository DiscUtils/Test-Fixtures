# ext4-4k-uninit-bg-no64

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

The descriptors are checksummed by the older crc16 scheme only: uninit_bg is set, while metadata_csum, metadata_csum_seed and 64bit are all off, so the descriptors are 32 bytes. The volume is one group of 2048 blocks and holds no files beyond the case folder.
