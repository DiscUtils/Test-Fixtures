# ext4-4k-dir-blocks-past-size

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

A linear folder of three blocks whose i_size says two: block 2 stays mapped with live entries, as an interrupted e2fsck -D can leave it.
