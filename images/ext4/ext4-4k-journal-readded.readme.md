# ext4-4k-journal-readded

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; a journal of 1024 blocks.

Made without a journal, then 110 files of 128 KiB written with debugfs under `/cases/EXT4-JOURNAL-068` and the odd-numbered ones deleted, leaving free runs of 32 blocks. `tune2fs -O has_journal -J size=4` then built the journal inode in those runs, so inode 8 has an extent tree of depth 1 or more (the tally finds `extent.depth>=1` on inode 8). The leftover files are only the filler.
