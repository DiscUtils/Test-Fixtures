# ext4-4k-verity-desc-max

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

A verity file whose descriptor is exactly 16384 bytes, the most a reader takes: 256 bytes and a built-in signature of 16128, no real signature.
