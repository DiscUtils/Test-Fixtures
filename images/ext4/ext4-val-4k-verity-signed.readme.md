# ext4-val-4k-verity-signed

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

Verity files with 1000, 3840 and 8000 bytes of built-in signature, which are no real signatures, one file also salted. The descriptor is no longer 256 bytes and may cross blocks, while the file digest stays over its first 256 bytes.
