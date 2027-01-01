# xfs-val-zoned-001

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zoned; an internal log of 16384 blocks, clean; an external realtime section of 327680 blocks.

A zoned realtime device on an ordinary disk. There is no bitmap and no summary of free space: every realtime group is a zone, and the reverse map and a counter in its inode say how much of it is in use. Zones are empty, partly written, full, and full with half of the blocks given up again.

A reader gets this wrong when it looks for the bitmap that other realtime volumes have, or when it takes every block behind the last written one of a full zone for data.
