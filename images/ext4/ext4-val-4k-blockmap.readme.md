# ext4-val-4k-blockmap

**Facts** (generated from the build log and the tally): a 32 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features dir_index, dir_nlink, ext_attr, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 2048 blocks.

A block-mapped ext4 volume: it is formatted without the extent feature, so every file, directory, symlink and the journal and orphan file are mapped through i_block pointers. Its files reach the direct, single-indirect, double-indirect and triple-indirect ranges, in dense and sparse forms (holes at the start, middle and end, and an empty file with only a size). It also holds a directory of several blocks and a 100-byte slow symlink, all under `/cases/<ID>/`.
