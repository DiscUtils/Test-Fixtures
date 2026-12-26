# xfs-4k-log-append-untyped

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log with a buffer item whose type field is 0. Linux warns that it does not know the type, writes the block without a check, and goes on to a transaction that moves the data of one file.

A reader that stops at the item finds that file's data in its old place.
