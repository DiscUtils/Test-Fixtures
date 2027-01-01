# ext4-val-csum-018

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A volume with metadata_csum and s_creator_os FreeBSD holds a file whose inode checksum is wrong, to show that the original driver does not check the inode checksum for a volume that another OS made, while e2fsprogs does.
