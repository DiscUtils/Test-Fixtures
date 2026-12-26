# ext4-4k-orphan-file-max

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The orphan file (inode 12) is 2097152 bytes, that is 512 blocks of 4096 bytes, the largest size the kernel mounts (EXT4_MAX_ORPHAN_FILE_BLOCKS). It was requested with `-E orphan_file_size=512` and is empty: no orphans are recorded. A request of 16M is clamped by mke2fs to 8 blocks, so that case needs a volume of its own.
