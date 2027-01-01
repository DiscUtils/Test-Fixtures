# ext4-grd-journal-065

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, needs_recovery, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

the first tag of a one-block transaction names block 2048, which is the volume's block count, one past the last block.

A wrong reader: A reader that replays tags without a range test writes the logged block past the end of the image, growing the file, or crashes.

What fails: the volume. What still reads: nothing: the mount is refused, so no path of the volume is readable.
