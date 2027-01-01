# ext4-grd-xattr-041

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The attribute block of a file is at block 0xFFFF0000, far past the end of the volume.

A wrong reader: A reader that takes i_file_acl without a range test reads at a place far outside the volume.

What fails: the file: Linux gives EUCLEAN at its name. What still reads: every other object, the second file with its attribute among them.
