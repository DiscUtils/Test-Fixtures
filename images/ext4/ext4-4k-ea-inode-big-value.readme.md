# ext4-4k-ea-inode-big-value

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An xattr value of 70000 bytes in an EA inode (EXT4-XATTR-041): above the VFS limit of 65536 bytes, so no kernel path writes it, and within the driver's 16 MiB (EXT4_XATTR_SIZE_MAX). It is written by debugfs `ea_set -f` of the e2fsprogs 1.47.4-easet writer, whose debugfs reads the whole value file (the stock one reads one block); libext2fs writes the whole value. The driver lists `user.big` and refuses getxattr with E2BIG; the pinned debugfs refuses to read EA-inode values above 64 KiB, so the dump shows no xattr of the owner and the case is seen on the EA inode's own size.
