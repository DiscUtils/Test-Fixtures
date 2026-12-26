# xfs-4k-quota-rt

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean; an external realtime section of 24576 blocks.

User quota on a volume with a realtime device: one user with realtime limits, realtime blocks in use and a running realtime timer.

The realtime device is a second disk. User 1000 is over the soft limit for realtime blocks.
