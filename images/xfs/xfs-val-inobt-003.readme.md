# xfs-val-inobt-003

**Facts** (generated from the build log and the tally): a 1000 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The last allocation group is shorter than the others. It holds a large filler with many small free holes, and files whose inodes lie in the chunk that ends at the group's last inode. A reader or checker that takes every group for full size bounds these wrongly.
