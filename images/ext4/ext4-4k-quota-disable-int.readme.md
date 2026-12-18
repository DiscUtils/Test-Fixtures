# ext4-4k-quota-disable-int

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

A quota volume on which a host step ran debugfs clri on inode 3, the state an interrupted quota disable leaves: a scratch debugfs stat shows inode 3 with mode 0, 0 links and size 0 while the superblock still names it as the user quota inode. Inode 4 stays a 6144-byte group quota file. The case has no tally rule, so this check rests on that stat and the dump's "User quota inode: 3" line.
