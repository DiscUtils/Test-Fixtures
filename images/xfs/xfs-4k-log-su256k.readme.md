# xfs-4k-log-su256k

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The largest log stripe unit, 256 KiB, which is also the largest size of a log record.

A reader with a fixed record buffer of 32 KiB, the size without a stripe unit, or one that takes the padding for damage gets this wrong.
