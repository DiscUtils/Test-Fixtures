# xfs-4k-edit-quota-fixed

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

One user dquot with the largest 64-bit block hard limit, block count and inode count. A reader that keeps these signed gets -1. The driver reads it; xfs_repair reports wrong counts.
