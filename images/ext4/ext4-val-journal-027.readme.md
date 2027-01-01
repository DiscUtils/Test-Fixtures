# ext4-val-journal-027

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, needs_recovery, resize_inode, sparse_super; a journal of 1024 blocks.

Made without a journal. Files of 128 KiB fill the volume, and every second one is deleted, which leaves free runs of 32 blocks. `tune2fs` then put the journal into those runs, so that its inode needs an index block above its extents. The log holds one transaction that was never replayed, with new bytes for the first block of f000. The other files are only filler.
