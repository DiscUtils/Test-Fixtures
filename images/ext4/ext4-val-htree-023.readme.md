# ext4-val-htree-023

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, resize_inode, sparse_super; a journal of 1024 blocks.

dir_index feature cleared on a metadata_csum volume whose htree directory keeps EXT4_INDEX_FL and its index root (left by tune2fs 1.45.6 -O ^dir_index)

A wrong reader: The reader returns an empty or partial folder without an error, takes bytes of the index root for names, or refuses the whole volume because one folder has INDEX_FL without dir_index. (This volume has metadata_csum; tune2fs 1.45.6 cleared dir_index and left INDEX_FL and the index root in place.)

Linux 3.16 reads the folder block by block and gives all 200 names. Linux 5.10 and later give an error for the folder: an index flag on a volume without dir_index but with checksums.
