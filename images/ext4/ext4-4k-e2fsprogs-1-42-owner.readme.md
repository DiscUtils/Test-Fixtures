# ext4-4k-e2fsprogs-1-42-owner

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, resize_inode, sparse_super, uninit_bg; a journal of 1024 blocks.

The root directory here belongs to uid 1000 and gid 1000, not root. Before version 1.42.8, mke2fs gave the root directory to whichever non-root user ran it, and this volume was formatted by mke2fs 1.42.4 running as user 1000 through setpriv. A reader should report the root directory's owner from its inode, the same as for any other directory.
