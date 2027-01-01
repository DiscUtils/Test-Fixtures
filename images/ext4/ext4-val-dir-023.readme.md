# ext4-val-dir-023

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A folder of 400 names whose index flag is cleared, so that it is read block by block. The record length of the first entry of its second block is 0, which stands for the whole block: the 49 names behind it in that block are gone, and the other 351 are listed. Linux before 6.19 and e2fsprogs take the 0 for damage.
