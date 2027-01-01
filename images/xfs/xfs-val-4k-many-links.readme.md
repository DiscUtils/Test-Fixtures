# xfs-val-4k-many-links

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, projid32, reflink, rmapbt, spinodes; an internal log of 3075 blocks, clean.

A file with 65536 names, one more than 16 bits hold, and a file whose access list has 5461 entries, the most that a value of 65536 bytes takes. The log is the smallest that mkfs.xfs takes for a volume of this size.

A reader that keeps the link count in 16 bits gets 0. The folder `/cases/XFS-INODE-040/subject` carries the realtime flag on a volume without a realtime device: its file lies on the data device.
