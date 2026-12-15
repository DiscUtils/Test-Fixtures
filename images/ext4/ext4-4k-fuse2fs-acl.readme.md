# ext4-4k-fuse2fs-acl

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Default-profile volume with an access ACL of only the three base entries, stored through fuse2fs as a raw system.posix_acl_access value (the kernel would turn such an ACL into mode bits).
