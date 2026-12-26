# ext4-1k-inv-layout-011

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 4096 blocks.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-LAYOUT-011: s_first_data_block set from 1 to 0 on a 1 KiB-block volume without bigalloc. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Break of EXT4-INV-LAYOUT-011: s_first_data_block set from 1 to 0 on a 1 KiB-block volume without bigalloc.
