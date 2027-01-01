# ext4-chk-xattr-038

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The hash of an attribute whose value lies in an inode of its own is wrong: e_hash of its entry is 0x12121212. The checksum of the attribute block is right. Linux checks this hash.

A wrong reader: A reader that meets the wrong hash drops user.big without an error, or refuses the whole volume.

What fails: the reference reader (Linux 7.3, ro) gets an error at /cases/EXT4-XATTR-017/subject (getxattr:user.big EUCLEAN). What still reads: every other path of the view (6 of 7 paths answer without an error).
