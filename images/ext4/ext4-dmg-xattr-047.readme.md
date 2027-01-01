# ext4-dmg-xattr-047

**Facts** (generated from the build log and the tally): a 1 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

This disk is a volume without a journal on which the ext_attr feature bit is clear while a file keeps its attribute block, as a lost superblock write after the first attribute leaves it. It replaces an earlier disk that had a journal, on which the superblock change goes in the same transaction. Linux still shows the file's ACL and user attribute; a reader that trusts the bit shows none.
