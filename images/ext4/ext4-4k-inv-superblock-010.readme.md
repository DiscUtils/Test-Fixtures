# ext4-4k-inv-superblock-010

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-SUPERBLOCK-010: the backup superblock in group 1 (block 256 of the parent) with its 16 uuid bytes zeroed and s_checksum recomputed (crc32c computed on the host from the parent image: bytes AC FB BA 07).
