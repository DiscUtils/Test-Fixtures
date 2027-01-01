# ext4-val-4k-ea-odd-entries

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ea_inode, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

Sound but unusual attributes on a volume written by Linux 5.10: an EA-inode entry hashed over signed name bytes, a Lustre EA inode whose entry hash means nothing, and name indexes 5 and 11 in front of an ordinary attribute. A reader that is strict where the driver is lenient loses a value or the listing.
