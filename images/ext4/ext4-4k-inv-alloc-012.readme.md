# ext4-4k-inv-alloc-012

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Break of EXT4-INV-ALLOC-012: group 0's bg_free_blocks_count raised from 100 to 101 (parent dump) and the superblock free blocks count from 8908 to 8909, so only the group count and the bitmap disagree.
