# ext4-4k-inv-alloc-010

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-ALLOC-010: group 0's bg_inode_bitmap set to 2, the block of its own block bitmap (blocks 2 and 18 in the parent dump), descriptor checksum recomputed. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-ALLOC-010: group 0's bg_inode_bitmap set to 2, the block of its own block bitmap (blocks 2 and 18 in the parent dump), descriptor checksum recomputed.
