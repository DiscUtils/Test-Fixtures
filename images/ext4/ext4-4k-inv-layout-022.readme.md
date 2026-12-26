# ext4-4k-inv-layout-022

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Group 0 claims 2047 of its 2048 inodes unused, which leaves the reserved inodes 2 to 10 in the uninitialised part; it has neither the INODE_UNINIT nor the ITABLE_ZEROED flag (made with lazy_itable_init=1). The driver's lazy-init thread reports the group a few seconds after a read-write mount; a short mount does not see it. e2fsck resets the count.
