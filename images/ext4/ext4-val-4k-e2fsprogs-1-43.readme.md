# ext4-val-4k-e2fsprogs-1-43

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, project, quota, resize_inode, sparse_super; a journal of 1024 blocks.

mke2fs, debugfs and tune2fs of e2fsprogs 1.43.3 made this volume. A symbolic link has a target of 4096 bytes that fills its block
without a NUL (EXT4-VAL-SYMLINK-010); debugfs wrote it with the library function that mke2fs -d and fuse2fs of that release use.
Also on the disk: a file whose two attributes stand as one sorted list, and a project quota file that `tune2fs -Q usrquota,grpquota`
charged to user and group 0.
