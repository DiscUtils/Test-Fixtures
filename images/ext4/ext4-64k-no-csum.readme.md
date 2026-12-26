# ext4-64k-no-csum

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 64 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

A volume with 64 KiB blocks and without metadata_csum or metadata_csum_seed, so its directory blocks carry no checksum tail. Its directories, including lost+found and the one made by the build, are the subjects of the directory block rules for this block size.
