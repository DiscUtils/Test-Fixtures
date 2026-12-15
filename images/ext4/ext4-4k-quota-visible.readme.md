# ext4-4k-quota-visible

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Visible quota files on a volume without the quota feature: each began as quotacheck output and was then kept up to date by the driver, mounted with usrjquota=aquota.user and turned on by quotaon. The vfsv0 file has entries for uids 0 to 21, so it needs a second data block (7 blocks in all). The vfsold file has 40-byte entries up to uid 1000, written by a 7.3 kernel that includes the old quota format. One vfsv1 file was turned off cleanly, so its flags are cleared. The other vfsv1 file was still on when the volume was remounted read-only, so it keeps IMMUTABLE and NOATIME.
