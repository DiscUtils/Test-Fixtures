# xfs-val-4k-dirty-256k

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A dirty log written with the largest log buffers, 256 KiB: one large checkpoint in records with eight header blocks, read back by a mount with the default size.

A reader must take the size of the records from their headers, not from its own buffer size.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
