# xfs-4k-log-min

**Facts** (generated from the build log and the tally): a 16 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 1 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 2001 blocks, clean.

The smallest volume mkfs.xfs makes for the default features: 16 MiB, one allocation group, a log of 2001 blocks, two small files. A reader that expects a larger log, the usual 300 MiB, or a second superblock in another allocation group fails on a volume that the driver mounts and reads.
