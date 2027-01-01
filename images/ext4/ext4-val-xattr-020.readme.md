# ext4-val-xattr-020

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 64 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

The largest block size on the smallest volume it fits: a single group of 256 blocks, with s_blocks_per_group at the mke2fs cap 65528 and s_inodes_per_group 65024, the cap for 128-byte inodes (set with -N 65536). The two files under cases/EXT4-XATTR-035 each carry one user attribute in an external xattr block; the entry's e_value_offs is 0xFFFC for the 4-byte value and 0xFFF8 for the 8-byte value (read from the raw blocks). The 8 MiB inode table is why the image is 16 MiB. A two-level htree directory (EXT4-VAL-DIR-009) needs about 512 MiB of 64 KiB leaf blocks and is not on this image.
