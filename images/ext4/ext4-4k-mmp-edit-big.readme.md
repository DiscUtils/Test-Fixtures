# ext4-4k-mmp-edit-big

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Holds EXT4-MMP-016: a multi-mount protection volume whose s_mmp_update_interval was set to 301 with debugfs on the unmounted
image, just past the 300 seconds mke2fs and tune2fs accept (the tally reads 301 in the superblock and in the MMP block). The
value is kept small on purpose: e2fsck and a read-write mount wait about twice the interval before taking the volume, so
40000 made the checker run take most of a day.
