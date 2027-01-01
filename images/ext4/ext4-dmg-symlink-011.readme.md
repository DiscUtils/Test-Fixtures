# ext4-dmg-symlink-011

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, has_journal, huge_file, inline_data, large_file, resize_inode, sparse_super; a journal of 1024 blocks.

Past form: inline_data symlink of exactly 60 bytes without the system.data xattr

A wrong reader: A reader that takes the inode for a short link returns 59 of the 60 bytes, as Linux 3.16 to 6.12 do, or reads the bytes of the target as block numbers.

The 60 bytes of the target are in the inode, the flag for inline data is set, and the attribute system.data is missing. Linux 7.3 takes the inode for a short link and gives EUCLEAN, because a short link has less than 60 bytes. Linux 3.16 to 6.12 return 59 bytes. e2fsck empties the link.
