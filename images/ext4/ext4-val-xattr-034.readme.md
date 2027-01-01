# ext4-val-xattr-034

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

in an attribute block, user.b's e_value_offs names the 8 bytes of user.a's value, which are the same. No checksum covers the block.

A wrong reader: A reader that refuses two values at one place, a rule that only the checker has, gives an error for the attributes; a right one returns user.a and user.b, each samebyte.

Both attributes have the value samebyte, from the same 8 bytes of the block. Linux reads both. e2fsck reports the overlap.
