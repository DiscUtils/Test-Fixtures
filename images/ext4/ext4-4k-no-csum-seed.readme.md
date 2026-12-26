# ext4-4k-no-csum-seed

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A metadata_csum volume made with the profile default metadata_csum_seed switched off, so the checksum seed comes from the UUID and s_checksum_seed is unused. The UUID is non-zero; the all-zero UUID variant is not made here.
