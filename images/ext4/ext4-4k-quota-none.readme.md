# ext4-4k-quota-none

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

An ordinary ext4 volume on which the quota feature bit was switched on with a debugfs host step, after the driver's last mount; no quota file was created, so the superblock has no user, group or project quota inode. It tests a reader facing the quota feature with nothing to read.
