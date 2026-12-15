# ext4-4k-volume-short

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The superblock counts 4096 blocks (16 MiB) while the image file is 32 MiB, so the last 16 MiB belong to no block group; a reader must size the volume from the superblock, not from the device. The short volume was made on the unmounted image by lowering s_blocks_count of a 32 MiB format with debugfs and then repairing the counts and the bitmap padding with e2fsck, not with a blocks-count argument of mke2fs (the build tool appends the image path last). The used blocks end at block 1198 (free range 1199-4095).
