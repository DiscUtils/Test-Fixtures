# ext4-1k-htree-one-leaf

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An indexed directory of 84 names was rebuilt by e2fsck -D with a leaf slack of zero, so that all names fit one leaf and the dx_root has count 1 (EXT4-HTREE-018). The volume is without metadata_csum, so the root has no dx_tail. A valid form: reader and checker take it as it is.
