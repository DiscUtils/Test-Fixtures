# ext4-4k-shared-blocks

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, shared_blocks, sparse_super; a journal of 1024 blocks.

Three driver-written files under `cases/EXT4-EXTENTS-028/` were edited on the unmounted image with `debugfs`: `subject` and `twin` (one block each) both map physical block 1101, and `double` (two blocks) maps both of its logical blocks to block 1103 as two one-block extents. The blocks they gave up were freed, and the shared_blocks feature was set by `debugfs`, not by `e2fsdroid`, which the pinned e2fsprogs build does not provide. i_blocks still counts every mapped block, so the files' block counts exceed the data blocks in use, as under real deduplication.
