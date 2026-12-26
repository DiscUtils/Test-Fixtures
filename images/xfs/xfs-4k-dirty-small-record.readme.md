# xfs-4k-dirty-small-record

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A small dirty log that was written with log buffers of 64 KiB. Every record has two header blocks, although its data would need only one. The number of header blocks follows from the size of the buffers and not from the length of the record.
