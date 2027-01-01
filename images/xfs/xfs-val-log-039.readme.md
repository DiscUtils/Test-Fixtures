# xfs-val-log-039

**Facts** (generated from the build log and the tally): a 6 GiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 2 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 521728 blocks, clean.

The largest log an XFS volume can have, 2038 MiB, almost all of it zeros.

A reader that loads the whole log into memory, or counts its bytes in a signed 32-bit number together with an offset, gets this wrong.
