# ext4-dmg-acl-004

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, resize_inode, sparse_super; a journal of 1024 blocks.

ACL stored in the userspace format (version 2, 8-byte entries) by early libext2fs

A wrong reader: A reader that decodes ACL entries without checking a_version reads the version 2 userspace bytes as on-disk entries and shows invented permissions instead of failing the ACL lookup.

The value has version 2. The version on the disk is 1, so Linux gives EINVAL for the list and shows the file itself. e2fsck does not look at the value.
