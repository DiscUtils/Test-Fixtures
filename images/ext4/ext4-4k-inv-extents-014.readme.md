# ext4-4k-inv-extents-014

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-014: the last extent of the first leaf of /cases/EXT4-EXTENTS-005/subject (logical 678, physical 2836, from the parent's extent listing) given a length of 3 with extent_open/replace_node, so it reaches the second index entry's ei_block 680; replace_node recomputes the leaf checksum.
