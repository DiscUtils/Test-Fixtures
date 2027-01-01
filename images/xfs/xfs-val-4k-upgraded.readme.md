# xfs-val-4k-upgraded

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Large timestamps and large extent counters were turned on after files had been made. Old and new inodes lie side by side.

A reader must go by the flags of each inode, not by those of the volume.
