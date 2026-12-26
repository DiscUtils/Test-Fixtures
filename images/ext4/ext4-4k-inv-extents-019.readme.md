# ext4-4k-inv-extents-019

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-EXTENTS-019: the first index entry of the middle index block (physical block 2444, root's ei_leaf of /cases/EXT4-EXTENTS-007/subject) pointed at the middle block itself with extent_open/down/replace_node; replace_node recomputes the block checksum.
