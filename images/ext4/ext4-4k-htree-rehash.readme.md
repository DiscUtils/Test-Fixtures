# ext4-4k-htree-rehash

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Two directories filled by the driver with 255-byte names (400 and 369) and then rebuilt by a host e2fsck -fyD, so the leaves are packed and the index is full by construction. The volume uses 1 KiB blocks with metadata_csum (a choice, so both cases share one image): htree_dump of the removed case "A full top index block on a volume with checksums" (see EXT4-HTREE-003)'s subject shows a dx_root with count 123 equal to limit 123 and no interior level; EXT4-HTREE-019's subject has root count 2 (limit 123) over two dx_nodes with counts 126 (limit 126) and 8 (limit 126). Neither case has a rule; both are claimed from the htree_dump.
