# xfs-4k-log-end-dirty

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 2001 blocks, dirty.

A small log that was written round once and not closed. Its last record ends at the very end of the log and holds one transaction, which moves the data of one file.

A reader has to find the head at the first block of the log, then replay that last record.
