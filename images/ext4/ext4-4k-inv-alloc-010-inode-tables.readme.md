# ext4-4k-inv-alloc-010-inode-tables

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks, 256-byte inodes; features 64bit, dir_index, dir_nlink, ext_attr, extent, extra_isize, filetype, flex_bg, huge_file, large_file, resize_inode, sparse_super; no journal.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. EXT4-INV-ALLOC-010: group 1's inode table pointed at group 0's inode table. The mistake it shows: A reader that does not check for overlaps returns group 0's inodes for group 1's names: sound-looking but wrong files. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

Two groups name one inode table. A program that does not check for the overlap returns wrong files for group 1's names; the driver refuses the mount.
