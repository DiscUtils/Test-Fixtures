# xfs-val-log-157

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

XFS keeps the log in the byte order of the machine that writes it, and all other structures in big-endian order. The last record of this log is as a big-endian machine leaves it at an unmount. The log is clean, so any machine can read the volume.
