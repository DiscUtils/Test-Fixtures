# ext4-4k-convert-off

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_nlink, ext_attr, extent, extra_isize, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 1024 blocks.

The directory `/cases/EXT4-HTREE-023/subject` (9 blocks) was indexed by the driver while dir_index was on; tune2fs -O ^dir_index,^filetype,^resize_inode then ran on the unmounted image. With metadata_csum on, tune2fs rewrote the directory, so it holds leaf-style blocks and no htree. The dirents keep their file type bytes, s_reserved_gdt_blocks is still 7, and VALID_FS is cleared. A directory with INDEX_FL on a volume without dir_index (the removed case "Indexed directory left on a volume whose directory-index feature was switched off" (see EXT4-CONVERT-018)) is not here: it needs the feature off without metadata_csum.
