# ext4-4k-orphan-file-unwritten

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The orphan file (inode 12) keeps its 32 allocated blocks but its extent is flagged unwritten (ee_len 32800), made by `set_inode_field <12> block[4] 32800` on the unmounted image. The stored blocks, with their tail magic, are left as mkfs wrote them. The tally holds the case rule (extent unwritten on a regular file).
