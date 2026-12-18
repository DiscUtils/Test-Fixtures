# ext4-4k-ea-inode-crash

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, orphan_present, sparse_super; a journal of 1024 blocks.

This is not a crash image: a cleanly unmounted volume was edited on the host, because a held owner keeps its EA inode referenced. EA inode 16 (the 5000-byte user.big of its owner) has links 0 and both reference words 0, keeps EA_INODE_FL and its blocks, and slot 0 of the orphan file names it with orphan_present set and a recomputed block checksum. s_last_orphan stays 0 and the kernel mounts the image read-only.
