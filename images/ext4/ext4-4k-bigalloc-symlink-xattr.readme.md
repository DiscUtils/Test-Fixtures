# ext4-4k-bigalloc-symlink-xattr

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 64 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

On bigalloc, a short symlink with an attribute block, which i_blocks charges with a whole cluster, and an indexed folder of UTF-8 names under the signed hash. A reader that subtracts one block for the attribute block takes the link for a slow one.
