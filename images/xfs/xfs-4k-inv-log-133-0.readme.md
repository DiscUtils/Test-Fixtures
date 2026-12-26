# xfs-4k-inv-log-133-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-133: In the last INODE item of the log, region 0, byte 2, 2 bytes (byte 157336462 of the image): `0000`, was `0400`. The mistake it shows: One that checks nothing: /f has the type 'other' for 'file', and the content 'None' for '988d9619f6d3138485c9a203'; right is a refusal of the volume. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: An inode log item's xfs_inode_log_format has ilf_size between 1 and XLOG_MAX_REGIONS_IN_ITEM, and no more regions follow than ilf_size counts. The rest of the volume is sound.

The break: In the last INODE item of the log, region 0, byte 2, 2 bytes (byte 157336462 of the image): `0000`, was `0400`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `bad number of regions (0) in inode log format`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
