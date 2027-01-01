# ext4-val-4k-max-file

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Two sparse files, `/cases/EXT4-EXTENTS-024/subject` and `/cases/EXT4-FILESIZE-003/subject`, each of size 17592186040320 bytes (2^32 - 1 blocks of 4 KiB, the driver's maximum) with one 4 KiB block of data at offset 17592186036224, the highest logical block 0xFFFFFFFE. The view reports one hole `[0, 17592186036224)` for each and hashes only the data range, so the 16 TiB files observe in seconds. It tests a reader's handling of the largest file size and extent offset without any need to read the holes.
