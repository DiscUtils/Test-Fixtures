# ext4-4k-ea-inode-big-value

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

ea_inode volume with 4 KiB blocks holding an xattr value of 70000 bytes in an EA inode, above the VFS limit of 65536 (XATTR_SIZE_MAX) and within the reader's 16 MiB (EXT4_XATTR_SIZE_MAX): written by debugfs ea_set -f of e2fsprogs 1.47.4-easet (debugfs reading the whole value file; the stock debugfs reads one block), since no kernel path writes such a value.
