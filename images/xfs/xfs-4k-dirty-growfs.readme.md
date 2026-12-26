# xfs-4k-dirty-growfs

**Facts** (generated from the build log and the tally): a 400 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A volume grown from four allocation groups to six, then folders and files in the new ones, cut off: the new size is in the log, the primary superblock still has the old one.

A reader must take the number of groups from the superblock in the log before it applies the items of the new groups.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
