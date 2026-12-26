# ext4-4k-kernel-5-10-casefold

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

One file whose xattr block was written by two kernels: the v5.10 driver stored `user.é` with its name hash taken over signed bytes, and a later boot of the v7.3 driver added `user.è` to the same block with the unsigned hash. The block (refcount 1) therefore holds both hash forms side by side, so a reader that checks entry hashes must accept either form. The design's second step group boots the other kernel through its per-step `"kernel"` key.
