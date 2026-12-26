# xfs-4k-single-ag

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 1 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

One allocation group spans the volume, so there is no second copy of the superblock.

A reader must not ask for one. `xfs_repair` has nothing to compare the superblock with, and refuses the volume unless it is told to go on.
