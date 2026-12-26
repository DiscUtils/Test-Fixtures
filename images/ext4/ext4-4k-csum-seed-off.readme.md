# ext4-4k-csum-seed-off

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A metadata_csum volume made with metadata_csum_seed, given a new UUID by tune2fs and then stripped of the seed feature on the unmounted image, with e2fsck -fy before and after. The feature bit is clear in the superblock while s_checksum_seed (offset 624) still holds a non-zero value, 0x193d3540, left from the feature era. It stands for the stale-seed case: a reader must derive the seed from the current UUID.
