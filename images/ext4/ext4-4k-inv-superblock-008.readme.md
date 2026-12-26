# ext4-4k-inv-superblock-008

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-SUPERBLOCK-008: the 64 bytes of s_mount_opts (superblock offset 512, volume bytes 1536-1599) filled with 'a', no NUL. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-SUPERBLOCK-008: the 64 bytes of s_mount_opts (superblock offset 512, volume bytes 1536-1599) filled with 'a', no NUL.
