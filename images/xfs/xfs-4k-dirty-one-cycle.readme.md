# xfs-4k-dirty-one-cycle

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 2001 blocks, dirty.

A small log (2001 blocks) filled once, its last record ending exactly at the end, then cut off: every block of the log carries the same cycle and the head is at block 0.

A reader looks for the head of the log where the cycle number changes. Here it changes nowhere, and the log is full all the same.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
