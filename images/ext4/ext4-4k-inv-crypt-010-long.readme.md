# ext4-4k-inv-crypt-010-long

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

A broken image: the length prefix of an encrypted fast symlink is 0xffff while i_size is unchanged. It is for a reader without the bound check, which reads past i_block or shows a clamped target.
