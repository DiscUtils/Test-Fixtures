# ext4-4k-inv-csum-003

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

Break of EXT4-INV-CSUM-003: the uninit_bg feature bit (ro_compat 0x10) added to a metadata_csum volume with debugfs feature uninit_bg.
