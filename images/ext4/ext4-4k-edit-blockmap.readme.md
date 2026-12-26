# ext4-4k-edit-blockmap

**Facts** (generated from the build log and the tally): a 16 TiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, sparse_super; a journal of 262144 blocks.

64bit volume of exactly 2^32 blocks of 4 KiB holding two block-mapped files (the extents flag cleared on empty files by debugfs) whose one direct pointer is above 2^31: 2149597184 (0x80204000, the top bit set; in group 65600, past the journal, which mke2fs puts in the middle group 65536) and 4294967295 (0xFFFFFFFF, the volume's last block). The blocks are marked in use by debugfs and e2fsck then corrects the free counts. A reader that keeps a block pointer in a signed 32-bit integer reads the wrong block. The image is sparse; its work folders are on XFS.
