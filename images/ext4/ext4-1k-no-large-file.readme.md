# ext4-1k-no-large-file

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A 1 KiB-block volume made with -O resize_inode,^large_file: the resize inode exists (15 reserved descriptor blocks at 3-17) while large_file stays clear even after the driver mounted and wrote it. Every inode is far below 2 GiB, so the resize inode's size fits without the feature. It covers a resize inode on a volume without large_file.
