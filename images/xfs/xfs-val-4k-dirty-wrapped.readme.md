# xfs-val-4k-dirty-wrapped

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 2001 blocks, dirty.

A small log (2001 blocks) that many transactions took past its end, cut off dirty: the tail in the first cycle, the head in the second, a record split over the end, records of the first cycle behind the tail and past the head.

A reader must go from the tail to the end of the log and on from its first block, and must leave the older records behind the head alone.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
