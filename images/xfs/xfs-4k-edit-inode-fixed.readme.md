# xfs-4k-edit-inode-fixed

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Two link counts that do not agree with the number of names. A file has the pinned count, 4294967295, which the driver never raises or lowers. A FIFO has 65537, more than the 16-bit count of old inodes could hold. The Linux driver shows both as they are; `xfs_repair` sets both to 1.

A reader gets these wrong when it cuts the count to 16 bits or shows it with a sign.
