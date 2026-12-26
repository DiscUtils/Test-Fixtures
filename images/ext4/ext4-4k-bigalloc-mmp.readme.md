# ext4-4k-bigalloc-mmp

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 16 KiB clusters, 256-byte inodes; features 64bit, bigalloc, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An mmp volume with bigalloc, so the MMP block (block 1080) sits on a volume whose allocation unit is a 16 KiB cluster. The tally shows a valid mmp checksum and intervals of 5.
