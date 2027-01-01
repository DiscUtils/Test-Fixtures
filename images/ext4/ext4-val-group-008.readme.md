# ext4-val-group-008

**Facts** (generated from the build log and the tally): a 40 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

A many-group volume at 4 KiB blocks, made with `-g 256` so every group is 256 blocks and the image has 40 groups: backup superblocks in groups 1, 3, 5, 7, 9 and the later powers, and a last flex group shorter than 16. `-E lazy_itable_init=0` sets INODE_ZEROED in every group, next to the INODE_UNINIT and BLOCK_UNINIT flags the groups without a backup carry. Group 0 has all 64 of its inodes used, and the bitmap blocks of group 2 (BLOCK_UNINIT, INODE_UNINIT) were filled with 0xFF afterwards, so stale bytes sit in blocks a reader must not read.
