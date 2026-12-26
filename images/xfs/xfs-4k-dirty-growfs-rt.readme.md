# xfs-4k-dirty-growfs-rt

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty; an external realtime section of 16384 blocks.

A dirty log after a realtime growfs on realtime groups: the primary superblock on disk still has 4 groups, the log raises it to 6, and a file written afterwards lies partly in the new groups.

A reader must take the number of groups from the superblock in the log before it applies the items of the new groups.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
