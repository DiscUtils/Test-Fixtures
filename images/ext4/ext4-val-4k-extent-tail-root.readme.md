# ext4-val-4k-extent-tail-root

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Field edits of extent trees built by the driver. Two five-extent files have a leaf block with eh_max 338 and 339 and the checksum tail at the matching offset (EXT4-VAL-EXTENT-014). A third has a non-zero ei_unused in its index root over the stale slots of the old leaf root, and a one-extent file has a non-zero eh_generation (EXT4-VAL-EXTENT-016).
