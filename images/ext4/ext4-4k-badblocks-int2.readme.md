# ext4-4k-badblocks-int2

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume left by `e2fsck -f -y -l LIST` with a one-entry list naming block 35, the second inode table block of group 0, aborted by the test_io channel at the first write of block 34 after the bad blocks inode was updated, before pass 1 and pass 2. Inode 1 in the image lists block 35 as its only bad block, while that block holds inodes 17 to 32, which the 24 case files `f00` to `f23` under `cases/EXT4-INODE-045/subject` are named by directory entries for; pass 2 of an uninterrupted run clears those entries, and here none was cleared.
