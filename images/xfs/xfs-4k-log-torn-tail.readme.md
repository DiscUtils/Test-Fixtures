# xfs-4k-log-torn-tail

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The log has gone round once, and its last record names an older one, just ahead of the newest, as the place to start from. That one fails its checksum: it was being overwritten.

A reader must start at the next record, and not give up.
