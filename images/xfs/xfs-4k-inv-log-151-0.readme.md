# xfs-4k-inv-log-151-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-151: A transaction with one type 4668 item was added at the end of the log (byte 157464583 of the image). In the last BUF item of the log, region 0, byte 8, 8 bytes (byte 157465148 of the image): `0d00000000000000`, was `0000000000000000`. In the last BUF item of the log, region 0, byte 8, 8 bytes (byte 157465148 of the image): `6800000000000000`, was `0d00000000000000`. In the last record of the log, data byte 225, 1 byte (byte 157465313 of the image): `01`, was `00`. The mistake it shows: goes on after the second start and applies the transaction: `f` begins with the letters `b` that the damaged transaction logs. That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

An operation of a transaction in the log says that the transaction starts, though it has started before and is not committed. The rest of the volume is sound.

The break: A transaction with one type 4668 item was added at the end of the log (byte 157464583 of the image). In the last BUF item of the log, region 0, byte 8, 8 bytes (byte 157465148 of the image): `0d00000000000000`, was `0000000000000000`. In the last BUF item of the log, region 0, byte 8, 8 bytes (byte 157465148 of the image): `6800000000000000`, was `0d00000000000000`. In the last record of the log, data byte 225, 1 byte (byte 157465313 of the image): `01`, was `00`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `xlog_recovery_process_trans: bad flag 0x1`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
