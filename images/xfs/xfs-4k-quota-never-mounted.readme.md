# xfs-4k-quota-never-mounted

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume that was formatted with user quota on and never mounted. The superblock says that quota is on, and no quota file exists yet. A reader must take the missing file for no records and not for damage.
