# ext4-1k-htree-hash-kinds

**Facts** (generated from the build log and the tally): a 4 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Three indexed folders of one volume, built with half_md4, tea and legacy by switching the superblock's default between mounts, each with ASCII and UTF-8 names. A reader has to take the hash version from each folder's own root.
