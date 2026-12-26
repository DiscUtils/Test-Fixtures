# xfs-4k-dirty-cow

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

Copy-on-write of one block of a shared file, cut off with the unused staging blocks left: CoW refcount records and CoW reverse-map records on the disk, and a dirty log that makes a mount free them.

The staging blocks belong to no file. A mount that may write frees them.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
