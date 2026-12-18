# ext4-4k-no-csum-mmp

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An mmp volume without metadata_csum, so the MMP block (block 1066) carries no checksum: the tally shows mmp.checksum 0x00000000 although the kernel driver rewrote the block with its node name and a clean sequence. A reader must not verify a checksum here.
