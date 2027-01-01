# ext4-grd-extent-032

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The last extent of a leaf starts at block 8184 of a volume of 8192 blocks and has 64 blocks: its start is inside, its end is not.

A wrong reader: A reader that tests the start of an extent alone reads 56 blocks behind the end of the volume.

What fails: the content of the file: read gives EIO; its name, size and times are there. What still reads: every other object; the file `other` beside it reads in full.
