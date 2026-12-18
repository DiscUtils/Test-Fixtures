# ext4-1k-mmp

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, mmp, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An mmp volume on 1 KiB blocks, where the 1024-byte MMP struct fills its whole block (block 1090) and its checksum sits in the last four bytes. The tally shows a nonzero mmp checksum and update and check intervals of 5, with the block written by the kernel driver at mount.
