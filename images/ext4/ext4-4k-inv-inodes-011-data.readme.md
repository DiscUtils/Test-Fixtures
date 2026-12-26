# ext4-4k-inv-inodes-011-data

**Facts** (generated from the build log and the tally): a 600 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

Break of EXT4-INV-INODES-011: a file of 24 KiB in one extent with the extents flag cleared, on a volume large enough that the header's first word (0x0001F30A) is a block of the volume.
