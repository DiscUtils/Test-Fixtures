# xfs-4k-inv-log-024-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-024: In the ICREATE item in the middle of the log, region 0, byte 8, 4 bytes (byte 157356060 of the image): `00000000`, was `00000020`. The mistake it shows: writes new inodes over the group headers. One that skips the damage and goes on shows the names after the whole log (`one-moved`, `two-moved`, `new`, 70 files in `many`). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

An item in the log makes inodes at block 0 of a group, where the superblock is. The rest of the volume is sound.

The break: In the ICREATE item in the middle of the log, region 0, byte 8, 4 bytes (byte 157356060 of the image): `00000000`, was `00000020`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `xlog_recover_do_icreate_trans: bad agbno`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
