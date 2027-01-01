# ext4-val-symlink-019

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

i_flags of a fast symlink becomes 0x80000 (extents flag set).

A wrong reader: A reader that trusts EXTENTS_FL on a fast symlink parses the target text as an extent header and fails to read the link.

The target is in the inode, and Linux takes a link without blocks for a short one before it looks at the flag. e2fsck clears the flag.
