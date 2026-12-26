# ext4-4k-ea-inode-crash

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, orphan_present, sparse_super; a journal of 1024 blocks.

An EA inode left recorded in the orphan file with its last reference dropped, made by field edit on a cleanly unmounted volume with ea_inode and orphan_file: the owner's in-inode xattr area is zeroed and its i_blocks set to 0, so that nothing refers to the EA inode.
