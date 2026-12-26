# xfs-4k-quota-bigtime

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, clean.

Bigtime added with xfs_admin after a user was over a soft limit. That user's dquot keeps the old form with the timer in seconds; a user added later has the new form. A reader must decide by each dquot's flag, not by the volume's feature.
