# ext4-val-xattr-046

**Facts** (generated from the build log and the tally): a 24 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, large_file, metadata_csum, metadata_csum_seed, orphan_file, resize_inode, sparse_super; a journal of 1024 blocks.

The first in-inode attribute entry, user.a with a 68-byte value, has its name byte rewritten to b, so the inode and its xattr block both hold an entry named user.b with different values; the inode checksum is recomputed.
