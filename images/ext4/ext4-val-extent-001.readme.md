# ext4-val-extent-001

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, ext_attr, extent, filetype, flex_bg, has_journal, large_file, sparse_super, uninit_bg; a journal of 1024 blocks.

The volume was made as ext3 with 256 blocks per group and without sparse_super, then tune2fs set extent, uninit_bg, flex_bg and sparse_super on the unmounted image, between two driver mounts. The file written before the change (`subject`, with an indirect block) is block-mapped and the one written after (`newer`) carries EXTENTS_FL, so both mappings sit on one volume with the extent feature set. flex_bg is set while s_log_groups_per_flex stays 0, uninit_bg left every group with only ITABLE_ZEROED, and the backup superblocks in groups sparse_super no longer lists were not removed; VALID_FS is cleared (state not clean) as tune2fs leaves it.
