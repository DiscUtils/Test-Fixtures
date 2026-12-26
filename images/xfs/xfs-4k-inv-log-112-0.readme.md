# xfs-4k-inv-log-112-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-112: In the last INODE item of the log, region 1, byte 5, 1 byte (byte 157344853 of the image): `02`, was `03`. The mistake it shows: One that checks nothing: it opens the volume and gives /cases/XFS-INV-LOG-112/f without an error, with wrong bytes or as an empty file; or it silently shows the tree from before the replay. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An inode log item that logs the data fork root (ILOG_DBROOT) belongs to an inode whose data fork format takes a root: BTREE, or META_BTREE of metatype rtrmap or rtrefcount. The rest of the volume is sound.

The break: In the last INODE item of the log, region 1, byte 5, 1 byte (byte 157344853 of the image): `02`, was `03`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `Filesystem has been shut down due to log error (0x2)`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
