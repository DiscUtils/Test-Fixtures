# ext4-64k-inv-layout-032

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 64 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

Break of EXT4-INV-LAYOUT-032: s_inodes_per_group set from 65024 to 66048 and s_inodes_count to 66048 (single-edit form of the record; the nine-edit table move is not built).
