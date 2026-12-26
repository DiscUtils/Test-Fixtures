# xfs-4k-dirty-quota

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

A volume with user, group and project quota cut off with a dirty log: dquot items and dquot buffers of all three types, inode buffers of unlinked files, a running timer and one dquot on the disk that is newer than its item.

A mount with quota applies the logged quota records too. One of them is older than the record on the disk, and Linux overwrites the newer one with it.

The volume was cut off, not unmounted. `view.jsonl` shows what a reader must show once it has applied the log.
