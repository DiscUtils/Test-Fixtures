# xfs-4k-inode256-v4

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 4 with 4096-byte blocks, 512-byte sectors, 256-byte inodes, 4 allocation groups; features attr2, ftype, lazysbcount, projid32; an internal log of 16384 blocks, clean.

The smallest inodes, 256 bytes, which only a version 4 volume can have. After the 100-byte inode core there is little room left, so a list of extents or a short directory moves out to blocks sooner than on other volumes.

A reader gets this wrong when it assumes 512-byte inodes, both in finding an inode in its block and in sizing the space behind the core.
