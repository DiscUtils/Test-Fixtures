# ext4-4k-state-errors-fsck

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The superblock error record was written on the unmounted image (state with ERROR_FS, error count 4, times with high bits set, inode, block, function and line, error code bytes 5 and 7) and then cleaned by e2fsck -f -y. Afterwards superblock bytes 404 to 511 (counters, low times, inode, block, function, line) are all zero, while bytes 632 to 635 still read 01 01 05 07: the time high bytes and the two error code bytes survive. dumpe2fs therefore prints times in 2106 (high bits only) and the error names EFSCORRUPTED and ENOKEY beside an empty record.
