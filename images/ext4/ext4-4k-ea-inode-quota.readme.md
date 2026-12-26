# ext4-4k-ea-inode-quota

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

The ea_inode and quota features are both on, and the kernel driver gave two files owned by uid 1001 the same 4100-byte user.big attribute, a value too large for the inode or an attribute block, so it is held in EA inodes (the dump lists user.big (4100) on both files). It tests a reader of the user quota file against inodes whose attribute values live in EA inodes.
