# ext4-4k-verity-edit

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

A directory, a symlink and a character device node (1,3) made by the driver had the verity inode flag set by `set_inode_field` on the unmounted image (0x180000 on the directory, 0x100000 on the others). None has a Merkle tree or descriptor. The tally holds a non-file inode with the verity flag on a volume with the verity feature.
