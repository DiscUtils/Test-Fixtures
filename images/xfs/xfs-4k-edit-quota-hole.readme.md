# xfs-4k-edit-quota-hole

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The user quota file has no first block, so there is no dquot for id 0 and ids in the first block have no record. A reader that ignores the extent's file offset reads the wrong dquot. xfs_repair reports the missing record; the edit also leaves the old block allocated and unowned.
