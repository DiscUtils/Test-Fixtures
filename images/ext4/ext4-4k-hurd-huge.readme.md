# ext4-4k-hurd-huge

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

This fixture holds a Hurd-creator volume with huge_file where one regular file's i_blocks is 2^32 + 8 sectors: the high word
sits in the first two osd2 bytes, which a Hurd inode otherwise uses for the fragment number and size. The file has one 4 KiB
block; its count was set with debugfs set_inode_field after tune2fs -O huge_file, because a file that really allocates 2 TiB
is past the image size rule. debugfs stat on this volume prints the high word as fragment number 1 and leaves it out of
Blockcount; the tally adds it back as the Linux driver reads it.
