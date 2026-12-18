# ext4-4k-convert-dirindex-off

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

The directory `/cases/EXT4-CONVERT-002/subject` (200 entries) is an htree with its dx root, but the volume no longer has the dir_index feature: e2fsprogs 1.45.6 tune2fs cleared the feature after the driver had built the index and left the directory's INDEX_FL in place. Linux 7.3 refuses the directory's inode on lookup ("Dir with htree data on filesystem without dir_index feature"), so the loaded view shows the directory but none of its entries.
