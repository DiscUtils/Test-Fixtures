# ext4-1k-casefold-crypt-rehash

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 1 KiB blocks, 256-byte inodes; features 64bit, casefold, dir_index, dir_nlink, encrypt, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

An encrypted casefolded folder of 3500 names that e2fsck -D indexed again in two levels: its index nodes state one entry more than Linux expects of them, so Linux warns and searches the folder in order.
