# ext4-4k-convert-csum-int

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume left by `tune2fs -O metadata_csum` stopped by the test_io channel right after it wrote block 1138, one leaf block of the 300-entry htree directory `cases/EXT4-CONVERT-016/subject` (inode 16, blocks 1134 to 1142). In the image inodes 2 to 16 carry inode checksums and the directory's root and leaf blocks 1134 to 1138 end in a checksum tail, while blocks 1139 to 1142 and inodes 17 and up are still unchecksummed. The superblock still lacks metadata_csum, since tune2fs writes it only at close.
