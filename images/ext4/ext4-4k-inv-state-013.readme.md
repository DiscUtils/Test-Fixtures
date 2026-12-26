# ext4-4k-inv-state-013

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-STATE-013: slot 0 of orphan file block 0 (physical block 1297, inode 12) set to 811, a regular file with link count 1 (/cases/EXT4-INODE-002/subject), with ob_checksum recomputed (the formula reproduces the stored checksum of the unedited block); orphan_present is clear.
