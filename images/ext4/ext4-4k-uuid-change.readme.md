# ext4-4k-uuid-change

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A metadata_csum_seed volume whose UUID was replaced by tune2fs -U on the unmounted image after a clean boot. The feature bit stays set and s_checksum_seed (offset 624) holds 0xe2aadfc6, the seed of the UUID the volume was made with, so it no longer matches the current UUID.
