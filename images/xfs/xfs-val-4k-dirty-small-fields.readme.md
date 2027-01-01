# xfs-val-4k-dirty-small-fields

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

The log of a volume with the older inode fields: times in seconds and nanoseconds, and extent counters of 16 and 32 bits. It also holds the extent list and the tree root of a file. The log stores these in another byte order or layout than the disk does, so a replay has to convert each of them.
