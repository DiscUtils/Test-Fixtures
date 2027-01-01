# ext4-grd-group-035

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, orphan_file, sparse_super; a journal of 1024 blocks.

The fourth sector of the group descriptors is zeros: the inode tables of groups 24 to 31 are at block 0.

A wrong reader: A reader that trusts the place reads the boot block and the superblock as inodes and shows garbage for the files of those groups.

What fails: the volume: Linux refuses the mount. What still reads: nothing for a strict reader; a lenient one has every object but the files whose inodes are in groups 24 to 26.
