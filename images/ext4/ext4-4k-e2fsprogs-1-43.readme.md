# ext4-4k-e2fsprogs-1-43

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, project, quota, resize_inode, sparse_super; a journal of 1024 blocks.

Older writer: formatted by mke2fs of e2fsprogs 1.43.3 with only a project quota file, then edited by that release's debugfs and
tune2fs. libext2fs 1.43.3 writes a slow symlink whose 4096-byte target fills its block with no NUL (EXT4-SYMLINK-012), a 60-byte
inline symlink with no system.data (EXT4-SYMLINK-013), xattrs as one sorted array (user.a before user.zz although user.zz was set
first, the removed case "In-inode attributes stored in sorted order by old mke2fs") and an ACL value stored untranslated in the userspace format, version 2 with 8-byte entries, which the v7.3
driver refuses with EINVAL (EXT4-ACL-008). `tune2fs -Q usrquota,grpquota` charges the project quota inode 12 to uid and gid 0
(the removed case "Old tools counted the project quota file itself in its owner's usage"). The writer routes are debugfs `symlink` and `ea_set`, which call the same libext2fs functions as the cases'
mke2fs -d and fuse2fs routes.
