# ext4-4k-mmp-300-crash

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, needs_recovery, orphan_file, orphan_present, resize_inode, sparse_super; a journal of 1024 blocks.

A volume with multiple mount protection and an update interval of 300 seconds, cut off shortly after the mount. The MMP block is left in the running state (sequence 1) with check_interval 600, the start value the kernel writes at mount (twice the interval, unclamped); a clean unmount would have overwritten it with a short measured value. Reading or checking a copy of this image takes minutes, since a volume that looks mounted makes the tools wait out the MMP interval.
