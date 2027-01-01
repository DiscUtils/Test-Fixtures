# xfs-val-log-011

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The log ends as after a power cut: a whole change, then a record with a wrong checksum, then a record of which one half was written.

In each folder one file moves its data by the whole change; the other must stay as it is.
