# ext4-4k-quota

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Hidden quota inodes 3 (user) and 4 (group), both regular files of mode 0600 with the immutable and extents flags, made by mke2fs and then filled by the kernel driver through chown. The user quota file holds 14 ids (i_size 6144, one data block) and the group file 15 ids (i_size 7168, a second data block). Quota limits were not set: setquota is not in the step allow-list.
