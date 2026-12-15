# ext4-4k-no-sparse-super

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file; a journal of 1024 blocks.

Eight groups of 256 blocks without sparse_super (and without resize_inode, which mke2fs requires then): every group, 1 to 7 included, has a backup superblock and a descriptor table, where sparse_super would leave groups 2, 4 and 6 bare. It exists for readers that place backups by the sparse_super rule.
