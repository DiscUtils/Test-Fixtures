# ext4-4k-os-freebsd

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The volume was formatted with `-o FreeBSD`, so the tally shows `ext4:sb.filesystem_os_type` as FreeBSD while metadata_csum stays on. Everything else is the plain ext4 default: it is the base layout with only the creator OS changed, for readers that treat a non-Linux creator differently. It holds one regular file made by the driver.
