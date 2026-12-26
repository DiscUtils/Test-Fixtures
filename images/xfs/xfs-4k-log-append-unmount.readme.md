# xfs-4k-log-append-unmount

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log with two transactions, one of which holds an unmount operation. Linux drops that transaction with a warning and replays the other, which moves the data of one file.

A reader that takes the unmount operation for the end of a clean log does not replay, and finds that file's data in its old place.
