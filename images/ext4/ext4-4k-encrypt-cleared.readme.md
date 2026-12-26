# ext4-4k-encrypt-cleared

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An encrypted directory with a file and a symlink (v2 policy) on a volume whose encrypt feature was cleared with debugfs after the driver wrote them; the tally holds the encrypt inode flag with the encrypt feature off.
