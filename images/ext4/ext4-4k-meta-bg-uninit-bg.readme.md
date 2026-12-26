# ext4-4k-meta-bg-uninit-bg

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, orphan_file, sparse_super, uninit_bg; a journal of 1024 blocks.

Eight groups of 256 blocks with meta_bg and uninit_bg set and no metadata_csum. Groups 0 and 1 carry a descriptor block, groups 3, 5 and 7 a backup superblock alone, and group 2, which has neither, is marked BLOCK_UNINIT. It tests the base metadata a reader computes for a BLOCK_UNINIT group on a meta_bg volume.
