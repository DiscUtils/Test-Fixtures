# xfs-4k-inv-log-021-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-021: In the BUF item in the middle of the log, region 0, byte 2, 2 bytes (byte 157334086 of the image): `0200`, was `0300`. The mistake it shows: takes the last part of the buffer for the head of the next item. One that skips the damage and goes on shows the names after the whole log (`one-moved`, `two-moved`, `new`, 70 files in `many`). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

A buffer in the middle of the log says it has two parts where it has three. The rest of the volume is sound.

The break: In the BUF item in the middle of the log, region 0, byte 2, 2 bytes (byte 157334086 of the image): `0200`, was `0300`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `bad number of regions (0) in inode log format`.

Linux does not compare the two counts. It reads the first bytes of the part that is left over as an item with an impossible number of parts.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
