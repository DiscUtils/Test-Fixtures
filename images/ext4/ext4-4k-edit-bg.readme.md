# ext4-4k-edit-bg

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, meta_bg, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

Group descriptors of a metadata_csum volume edited on the unmounted image, each checksum recomputed so the only faults are the edited fields. Group 0 has stale counts (7 free blocks, 60 free inodes, 3 directories) and one reserved byte set; groups 1 and 2 have non-zero bg_exclude_bitmap_hi and bg_exclude_bitmap_lo. Groups 0 to 7 each carry undefined bg_flags bits (0x0008 up to 0x8000, several bits together in groups 5 and 6) next to the defined flags. Only the primary descriptor table was edited; the backups keep the original values.
