# ext4-4k-no-csum-edit-htree

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One directory (inode 15) was grown by the driver, emptied down to 340 names, rebuilt by e2fsck -fD with no slack into a root block plus one leaf, then its root block was edited on the host. In the root, dx_root_info.info_length is 12 instead of 8, and limit 507, count 1 and the block-1 entry sit four bytes later (at offsets 36 to 43). The volume has no metadata_csum, so no checksum covers the edit.
