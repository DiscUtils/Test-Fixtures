# xfs-4k-log-crc-pad

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The last change in the log carries a checksum over four bytes less of the record's head, as some older writers on 32-bit machines made it.

A reader that knows today's checksum only drops the change and shows the data of a file at its old place.
