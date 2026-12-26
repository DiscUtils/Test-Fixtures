# xfs-4k-edit-leaf-one

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, spinodes; an internal log of 16384 blocks, clean.

The extent tree of a file has a first leaf with a single record, of 251 blocks that count as never written. Old data of a deleted file lies in them.

Those blocks read as zeros. A reader that stops at the first leaf loses the rest of the file.
