# xfs-4k-edit-sb-shared

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The superblock's flags say that the volume is read-only, an old marking for volumes that several machines share. Linux does not mount it read-write, and `xfs_repair` clears the flag.

A reader may show everything, but should not write.
