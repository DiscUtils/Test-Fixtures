# xfs-4k-edit-quota

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

A volume without a metadata directory, all three quota types on, with dquot values no writer leaves. The root dquot of each type holds its own grace periods and warning limits; a reader must not take them for expiry times. Other dquots hold warning counts, bigtime timers at the ends of their range, and reserved bytes that are not zero. All are valid: the driver reads them and xfs_repair changes nothing.
