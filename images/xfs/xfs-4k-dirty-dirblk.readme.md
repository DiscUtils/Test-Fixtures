# xfs-4k-dirty-dirblk

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

Two full 64 KiB folder blocks that only the log holds, each logged whole, in records of up to 128 KiB.

A buffer item of 64 KiB needs a bitmap of 16 words.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
