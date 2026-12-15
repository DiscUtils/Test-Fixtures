# ext4-4k-quota-project

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, project, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Reading the three quota inodes with project quota in play: the user and group files sit at inodes 3 and 4 and the project file at an ordinary inode (19 here), created by tune2fs after the volume's inodes were grown from 128 to 256 bytes. The inodes that existed before the growth keep i_extra_isize 0, so they hold no project id and are charged to project 0. One file added on the host carries project id 0xffffffff, the largest key the quota tree holds, and the quota files were rewritten by e2fsck at the end.
