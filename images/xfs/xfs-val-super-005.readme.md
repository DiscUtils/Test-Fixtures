# xfs-val-super-005

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 1024-byte sectors, 512-byte inodes, 4 allocation groups; features none; an internal log of 16384 blocks, clean.

Version 4 without ATTR2, written by Linux 2.6.12. Two files with very different data forks have their attribute fork at the same offset. A reader must use the offset in the inode and must not require the ATTR2 bit.
