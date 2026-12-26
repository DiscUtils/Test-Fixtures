# ext4-4k-rev0-zero-inode-size

**Facts** (generated from the build log and the tally): a 8 MiB image; ext4 with 4 KiB blocks; features none; no journal.

A revision 0 superblock with 0 in s_inode_size and s_first_ino, which revision 0 does not use (the constants are 128 and 11).
