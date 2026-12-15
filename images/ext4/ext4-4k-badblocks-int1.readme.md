# ext4-4k-badblocks-int1

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume left by `e2fsck -f -y -l LIST` with a list of fourteen blocks (1105 to 1118), aborted by the test_io channel at the first write of inode table block 34 after the bad blocks inode was updated, before pass 1. Inode 1 in the image maps direct blocks 1105 to 1116, an indirect block at 1117 and, inside that indirect block, entries 1117 and 1118: the indirect block sits on a block the new list also names as bad. The run was cut before pass 1 could clear it, and the volume still reads as clean.
