# xfs-4k-log-cycle-max

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A clean log holding one unmount record with cycle 0xffffffff; the rest of the log carries an older cycle (0xfefefefe). A reader that treats cycle numbers or LSNs as signed takes the log for older than the metadata.
