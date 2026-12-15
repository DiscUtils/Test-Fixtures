# ext4-4k-packed-meta

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Formatted with packed_meta_blocks and groups of 256 blocks (eight groups, 2048 blocks). In the group descriptors the block bitmaps of the eight groups are blocks 2 to 9, the inode bitmaps 10 to 17 and the four-block inode tables follow from block 18, all inside group 0, where the default flex_bg placement would give each flex group's metadata a place of its own. Plain, with no files beyond the case folder.
