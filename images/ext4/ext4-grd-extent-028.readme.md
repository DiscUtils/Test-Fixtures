# ext4-grd-extent-028

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The second sector of the only leaf of an extent tree is zeros: the extents 42 to 59 of a file have the length 0.

A wrong reader: A reader that steps on by ee_len stays at the same extent for ever; one that skips such extents gives zeros for the blocks they mapped.

What fails: the content of the file: read gives EIO; its name, size and times are there. What still reads: every other object; the file `other` beside it reads in full.
