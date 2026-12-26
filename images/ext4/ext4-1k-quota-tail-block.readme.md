# ext4-1k-quota-tail-block

**Facts** (generated from the build log and the tally): a 2 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, quota, resize_inode, sparse_super; a journal of 1024 blocks.

1 KiB-block quota feature volume whose user quota file has one block past dqi_blocks (mapped unwritten, i_size grown by one block), as a block appended before the info was written leaves it, and the inode hard limit of id 0 set to 2^63-1 by a byte edit.
