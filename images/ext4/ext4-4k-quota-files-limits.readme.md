# ext4-4k-quota-files-limits

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Volume without the quota feature holding two visible quota files with limits, different block and inode grace times and an id over both soft limits: vfsv0 (the file 'subject') and vfsold (the file 'old', written by a kernel with CONFIG_QFMT_V1, with an entry for uid 200000000 at an offset above 2^32).
