# ext4-4k-inv-verity-002

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super, verity; a journal of 1024 blocks.

Break of EXT4-INV-VERITY-002: the descriptor size trailer (last 4 bytes of file block 17 of inode 29, /cases/EXT4-VERITY-002/subject) set to 0xffffffff.
