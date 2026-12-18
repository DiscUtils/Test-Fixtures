# ext4-4k-quota-usr

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Made with mkfs quotatype=usrquota, so only the user quota inode exists: the superblock names inode 3 as the user quota file and has no group quota inode (the dump has no group line). It covers a reader that must not assume the user and group quota files come as a pair.
