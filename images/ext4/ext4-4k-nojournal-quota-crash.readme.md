# ext4-4k-nojournal-quota-crash

**Facts** (generated from the build log and the tally): a 512 KiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, quota, resize_inode, sparse_super; no journal.

A volume with quota and no journal whose power was cut while it was mounted: the state is "not clean". Two empty files of uid 1000 were synced with the volume, then six 20000-byte files of uid 1000 were fsynced together with their directory, which writes their inodes but not the quota file, so the user quota file (inode 3) still counts two inodes for uid 1000 while eight exist. The inode bitmap on disk does not yet mark the six later inodes, so the tally lists only the first two files; debugfs finds the other six by their directory entries.
