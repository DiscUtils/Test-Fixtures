# xfs-4k-short-volume

**Facts** (generated from the build log and the tally): a 133 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 4096 blocks, clean.

A volume that ends before its image does. mkfs.xfs leaves out a last allocation group below 16 MiB, so the last 5 MiB belong to no group. A reader takes the size from the superblock; one that takes it from the disk looks for a group that is not there.
