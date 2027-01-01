# xfs-val-4k-log-append-reuse

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A log to replay, with a block that a removed link used and a file uses now, and with the unfinished mapping of a preallocated extent over old bytes. A replay that ignores the cancelling of the block, or the flag of the extent, puts wrong bytes in a file.
