# ext4-grd-group-040

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, orphan_file, sparse_super; a journal of 1024 blocks.

The descriptor of group 24 puts its inode table at block 0xFFFFFFF0, on a volume of 10240 blocks.

A wrong reader: A reader that trusts the place reads far outside the volume, or fails there with a wrong offset, and shows garbage for the files of the group.

What fails: the volume: Linux refuses the mount. What still reads: nothing for a strict reader; a lenient one has every object but the files whose inodes are in group 24.
