# xfs-4k-kernel-2-6-12

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features none; an internal log of 2048 blocks, clean.

Version 1 inodes, which no current tool writes: Linux 2.6.12 and xfsprogs 1.3.0 made this volume. The link count is in the 16-bit field that later versions gave another use. The superblock says that its second feature word is not in use, so a reader must take none of the features named there as given. The current driver reads the volume; the current xfs_repair refuses it because of the inode version, so its cases are unchecked; a copy that the driver has mounted read-write is clean.
