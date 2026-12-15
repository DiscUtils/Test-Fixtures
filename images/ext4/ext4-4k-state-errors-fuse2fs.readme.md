# ext4-4k-state-errors-fuse2fs

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The error record here was written by fuse2fs, not by the kernel driver. The driver first wrote a 10-byte inline-data file. fuse2fs 1.47.4 then mounted the image and failed to truncate that file to 5 bytes, and recorded the failure. In fuse2fs's form of the record, the error block field holds the libext2fs error code 2133571494 (EXT2_ET_INLINE_DATA_NO_BLOCK), the function field holds the source file name `../../misc/fuse2fs.c` (line 2568), the inode is the file's, and the error code field is left empty. The volume is marked clean with errors.
