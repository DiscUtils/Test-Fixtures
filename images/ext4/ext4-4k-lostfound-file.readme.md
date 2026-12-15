# ext4-4k-lostfound-file

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A default-format volume on which the empty lost+found directory was removed and an empty regular file was created under that name. The view shows /lost+found as a file of size 0 and mode 0644 (inode 11), so the root entry names a regular file where tools expect a directory.
