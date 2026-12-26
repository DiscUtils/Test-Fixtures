# xfs-4k-fresh

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume exactly as mkfs.xfs leaves it; the driver has only read it (the design is read-only). The log holds mkfs's one record and its unmount block, the superblock's sequence number is zero, most inodes of the root chunk were never used, and the reverse map trees are single leaves. A reader can go wrong by treating this untouched state as damage: a record that names itself as tail, a zero sequence number, or never used inodes with zero counters.
