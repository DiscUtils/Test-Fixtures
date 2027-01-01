# ext4-chk-xattr-040

**Facts** (generated from the build log and the tally): a 64 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The hash of an attribute whose value lies in the attribute block is wrong: e_hash of its entry is 0x12121212. The checksum of the block is right. Linux passes over this hash; e2fsck checks it.

A wrong reader: A reader that compares the hash and drops the attribute without an error, or refuses the whole volume, loses what every other reader returns.

The hash of the attribute user.n3 is wrong and the checksum of its block is right. Linux does not check the hash and returns the value. e2fsck checks it. A reader that checks it may give an error for the attribute: right too.
