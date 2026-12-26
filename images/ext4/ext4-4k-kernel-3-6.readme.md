# ext4-4k-kernel-3-6

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Older driver: every mount and file of this volume is the v3.6 kernel's (built from the kernel.org tag in a Debian jessie
toolchain and booted in the build VM); only the format is the pinned mke2fs, without metadata_csum_seed, which v3.6 refuses. It
holds the epoch bits 1 1 that 64-bit kernels up to v4.3 stored for a 1950 date (0xDB3AEA00 with extra 0x00000003,
EXT4-TIME-016), a 14-block unwritten extent made initialized whole by zeroing when one block was written (EXT4-EXTENTS-029), a
written block split off an unwritten extent and merged into its initialized right neighbour without the block transfer of v3.10
(the leaf ends with unwritten 4-65 and initialized 66-67, EXT4-EXTENTS-030), and EOFBLOCKS on a file preallocated past EOF with
`fallocate -n` (EXT4-INODE-047). The view, dump and checker run use the pinned kernel v7.3 and e2fsprogs 1.47.4.
