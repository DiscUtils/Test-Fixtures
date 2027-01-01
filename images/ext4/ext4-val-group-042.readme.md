# ext4-val-group-042

**Facts** (generated from the build log and the tally): a 16 MiB image; ext4 with 64 KiB blocks, 128-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, metadata_csum, metadata_csum_seed, resize_inode, sparse_super; no journal.

s_inodes_per_group 66048 (above 65535) on a one-group volume of 64 KiB blocks, with inodes above 512 in use

A wrong reader: A reader that keeps the per-group inode count in 16 bits wraps 66048 to 512 and looks for the inodes above 512 of /cases/EXT4-VAL-GROUP-042 in group 1, which does not exist.

The one group has 66048 inodes, and those above 512 are found in it. Linux reads all files. e2fsck refuses the number, which is above its own limit.
