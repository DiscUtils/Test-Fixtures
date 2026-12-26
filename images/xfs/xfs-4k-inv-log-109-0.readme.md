# xfs-4k-inv-log-109-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-109: In the last INODE item of the log, region 1, byte 120, 8 bytes (byte 157336648 of the image): `1800000000000000`, was `0800000000000000`. The mistake it shows: One that checks nothing and believes the flag takes the data extent count from di_big_nextents, which is 0 here: /f has 6 zero bytes and no error. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: A log dinode with the NREXT64 flag (di_flags2 bit 4) occurs only on a filesystem with large_extent_counts and has di_nrext64_pad 0. The rest of the volume is sound.

The break: In the last INODE item of the log, region 1, byte 120, 8 bytes (byte 157336648 of the image): `1800000000000000`, was `0800000000000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Internal error Bad log dinode large extent count format at line 232 of file fs/xfs/xfs_inode_item_recover.c`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
