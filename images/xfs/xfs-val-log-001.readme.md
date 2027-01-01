# xfs-val-log-001

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an external log of 16384 blocks, clean; an external realtime section of 16384 blocks.

A log on a disk of its own, beside a realtime disk: three disks make one volume, and none says where the others are. The superblock has log start 0 and the data disk holds no log, so a reader that looks for one inside finds nothing. One file has its data on the realtime disk; its extents count from the start of that disk.
