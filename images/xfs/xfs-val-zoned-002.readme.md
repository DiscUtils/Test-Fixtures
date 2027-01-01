# xfs-val-zoned-002

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 4096-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, rmapbt, spinodes, zone_gaps, zoned; an internal log of 16384 blocks, clean; an external realtime section of 49152 blocks.

A zoned realtime device whose zones hold 12 MiB in 16 MiB, as shingled disks do. The driver makes such a volume only on a device with zones, so the format ran on a virtual one and its contents were copied to an ordinary disk. A reader that takes a group's size for its address stride finds the wrong blocks from the second zone on: one file is long enough to cross zones.
