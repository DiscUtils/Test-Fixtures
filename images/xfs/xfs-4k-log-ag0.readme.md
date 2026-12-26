# xfs-4k-log-ag0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

The log lies in allocation group 0 instead of a middle group. It takes most of that group, so the superblock's log address is a small number and the group has little free space.

A reader should find the log by its address in the superblock, and not by the usual place.
