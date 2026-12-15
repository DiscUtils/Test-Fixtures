# ext4-4k-e2fsprogs-1-41-resize-int

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

resize2fs 1.41.0 was started to shrink the volume to 12 MiB and stopped by its test I/O layer (abort on the write of block 2063) after block_mover had copied the whole 3 MiB file `subject` (blocks 3599-4366 to 1551-2318). The inode and the block count were not yet updated: the file still maps the old blocks, the superblock still says 8192 blocks and a clean, valid state (no error flag). The volume is consistent for e2fsck 1.47.4; the interruption shows only as the unreferenced copy of the file data.
