# ext4-4k-inv-alloc-013

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-013: group 1's bg_free_inodes_count raised from 5 to 6 (parent dump; group 0 has 0) and the superblock free inodes count from 2437 to 2438.
