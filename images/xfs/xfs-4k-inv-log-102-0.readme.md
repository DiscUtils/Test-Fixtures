# xfs-4k-inv-log-102-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-102: In the BUF item in the middle of the log, region 0, byte 16, 4 bytes (byte 157336124 of the image): `09000000`, was `01000000`. The mistake it shows: One that goes on behind the damage, or replays nothing at all. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

The volume breaks this rule: The first region of a logged buffer item (XFS_LI_BUF) is at least 20 bytes (up to blf_data_map) and long enough for the blf_map_size bitmap words that follow. The rest of the volume is sound.

The break: In the BUF item in the middle of the log, region 0, byte 16, 4 bytes (byte 157336124 of the image): `09000000`, was `01000000`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `bad buffer log item size (24)`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
