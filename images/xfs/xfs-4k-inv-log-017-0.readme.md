# xfs-4k-inv-log-017-0

**Facts** (generated from the build log and the tally): a 300 MiB image; XFS version 5 with 4096-byte blocks, 512-byte sectors, 512-byte inodes, 4 allocation groups; features attr2, bigtime, crc, exchrange, finobt, ftype, inobtcnt, lazysbcount, metadir, nrext64, parent, projid32, reflink, rmapbt, spinodes; an internal log of 16384 blocks, dirty.

**Refused** (generated from the manifest's `expect`): a right reader refuses this volume, with an error and in bounded time. XFS-INV-LOG-017: In the first record of the log, data byte 49, 1 byte (byte 157328945 of the image): `80`, was `00`. The mistake it shows: ignores the flag and replays the log, as if nothing was wrong. One that skips the damage and goes on shows the names after the whole log (`one-moved`, `two-moved`, `new`, 70 files in `many`). That is the strict answer. A lenient reader opens it, and gives exactly what the manifest says for one.

An operation in the first record of the log has a flag that does not exist. The rest of the volume is sound.

The break: In the first record of the log, data byte 49, 1 byte (byte 157328945 of the image): `80`, was `00`.

Linux 7.3 refuses every mount that reads the log. The kernel says: `xlog_recovery_process_trans: bad flag 0x80`.

A mount with `ro,norecovery` opens the volume without a look at the log. `xfs_repair` refuses every volume whose log is not replayed, so its answer is not about this break.
