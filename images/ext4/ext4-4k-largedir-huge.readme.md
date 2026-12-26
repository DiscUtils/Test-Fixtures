# ext4-4k-largedir-huge

**Facts** (generated from the build log and the tally): a 6 GiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_dir, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 16384 blocks.

large_dir volume with 4 KiB blocks holding one directory grown by the driver past 2 GiB: 110 files with 64000 hard links each, every name 255 bytes, need a three-level htree (two levels reach about 258,570 leaves, about 1 GiB, with metadata_csum); then all names but one per file are unlinked, and the directory keeps its size, since ext4 never shrinks a directory. About 2.5 GiB of real data, accepted by the user.
