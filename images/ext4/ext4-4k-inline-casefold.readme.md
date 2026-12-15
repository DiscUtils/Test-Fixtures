# ext4-4k-inline-casefold

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An empty directory was given the casefold flag (chattr +F) while it was still inline, then two subdirectories were made in it. The tally holds a directory inode with both the inline_data and casefold flags on a volume with both features, the combination EXT4-INLINE-013 asks for. The directory records stay inside the inode.
